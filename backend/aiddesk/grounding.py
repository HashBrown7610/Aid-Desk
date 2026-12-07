"""Post-generation grounding check: no extra LLM calls, only the already-loaded embedder.

Each sentence of an LLM answer that makes a claim is compared with the passages it cites:
- no citation from the model              -> dropped (the prompt requires one on every
                                             sentence; a citation is never added for it)
- supported by a cited page               -> kept as is
- supported only by another retrieved page -> the model's citation is re-pointed there
- supported by no retrieved page          -> dropped
The supported sentences that remain are shown. Only if none remain does the caller fall back
to the extractive answer (and hand off if that fails its checks too).

"Supported" = the sentence is close to some window of the passage (1-3 consecutive lines or
sentences, so table rows like "Full-time hours per quarter: 8+" count), shares enough key
terms with the passage, and every number in it appears in the passage.

Window embeddings are precomputed at ingest (data/index/windows.npz) so a check costs one
small embedding batch per answer; chunks missing from that file are embedded on first use.
Limits (measured on the Dec 2026 eval): it catches sentences that share little with any
passage and citations that point at the wrong page, but not a small drift inside a sentence
that otherwise repeats the passage ("...to maximize aid eligibility").

    python -m aiddesk.grounding      # (re)build windows.npz for the current index
"""
from __future__ import annotations

import hashlib
import re
import threading
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

WINDOWS_FILE = "windows.npz"
MIN_KEY_TERMS = 3  # shorter sentences ("Yes.", "Here's what the pages say:") carry no claim; not checked

_MARKER = re.compile(r"\[(\d+)\]")
_MARKERS_AT = re.compile(r"\s*(?:\[\d+\])+")
_NUMBER = re.compile(r"\d+")
_BULLET = re.compile(r"^(\s*(?:[-*•]|\d+[.)])\s+)")
# a sentence ends at . ! ? (plus any citation markers right after it) followed by space/end
_SENTENCE = re.compile(r"\S.*?(?:[.!?](?:\s*\[\d+\])*(?=\s|$)|$)")


def chunk_key(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:16]


def passage_windows(text: str) -> list[str]:
    body = text.split("\n", 1)[-1]  # drop the title prefix
    segs = [s.strip(" •​") for s in re.split(r"(?<=[.!?])\s+|\n+", body)]
    segs = [s for s in segs if s]
    out = []
    for i in range(len(segs)):
        for n in (1, 2, 3):
            if i + n <= len(segs):
                w = " ".join(segs[i:i + n])
                if len(w) >= 20:
                    out.append(w)
    return out


def _unit(m: np.ndarray) -> np.ndarray:
    m = np.asarray(m, dtype="float32")
    if m.ndim == 1:
        m = m[None, :]
    n = np.linalg.norm(m, axis=1, keepdims=True)
    n[n == 0] = 1.0
    return m / n


class WindowIndex:
    """Normalised embeddings of every chunk's windows, keyed by chunk text."""

    def __init__(self, embedder, vectors: dict[str, np.ndarray] | None = None):
        self.embedder = embedder
        self.vectors: dict[str, np.ndarray] = vectors or {}
        self._lock = threading.Lock()

    def embed(self, texts: list[str]) -> np.ndarray:
        return _unit(np.array(self.embedder.embed_documents(texts), dtype="float32"))

    def get(self, chunk_text: str) -> np.ndarray | None:
        key = chunk_key(chunk_text)
        with self._lock:
            if key not in self.vectors:  # not precomputed (new index, other retriever, tests)
                w = passage_windows(chunk_text)
                self.vectors[key] = self.embed(w).astype("float16") if w else np.zeros((0, 1), "float16")
            v = self.vectors[key]
        return v.astype("float32") if len(v) else None

    @classmethod
    def build(cls, docs, embedder) -> "WindowIndex":
        """Embed every chunk's windows in one batched call (much faster than chunk by chunk)."""
        texts = list(dict.fromkeys(d.page_content for d in docs))
        wins = [passage_windows(t) for t in texts]
        flat = [w for ws in wins for w in ws]
        vecs = cls(embedder).embed(flat).astype("float16") if flat else np.zeros((0, 1), "float16")
        out, i = {}, 0
        for t, ws in zip(texts, wins):
            out[chunk_key(t)] = vecs[i:i + len(ws)] if ws else np.zeros((0, 1), "float16")
            i += len(ws)
        return cls(embedder, out)

    def save(self, path: Path) -> None:
        np.savez_compressed(path / WINDOWS_FILE, **self.vectors)

    @classmethod
    def load(cls, path: Path, embedder) -> "WindowIndex":
        f = path / WINDOWS_FILE
        if not f.exists():
            return cls(embedder)
        with np.load(f) as z:
            return cls(embedder, {k: z[k] for k in z.files})


@dataclass
class Grounded:
    text: str                       # answer with unsupported sentences removed, markers = hit numbers
    path: str                       # ok | re-cited | trimmed | fallback
    checked: int = 0
    dropped: list[str] = field(default_factory=list)   # all dropped sentences (incl. uncited)
    recited: list[str] = field(default_factory=list)
    uncited: list[str] = field(default_factory=list)   # dropped because the model gave no citation


class Grounder:
    def __init__(self, windows: WindowIndex, min_support: float, min_overlap: float, tokens):
        self.windows, self.min_support, self.min_overlap = windows, min_support, min_overlap
        self._tokens = tokens  # pipeline's key-term tokenizer (stop words, chat spellings, stems)

    # ---- scoring ------------------------------------------------------------------
    def support(self, sentence: str, sent_vec: np.ndarray, hit_text: str) -> float:
        """Similarity to the closest window, or 0 when key terms / numbers don't match."""
        wv = self.windows.get(hit_text)
        if wv is None:
            return 0.0
        terms = self._tokens(sentence)
        overlap = len(terms & self._tokens(hit_text)) / max(len(terms), 1)
        hit_numbers = set(_NUMBER.findall(hit_text))
        if overlap < self.min_overlap or not set(_NUMBER.findall(sentence)) <= hit_numbers:
            return 0.0
        return float((wv @ sent_vec).max())

    # ---- answer -------------------------------------------------------------------
    def check(self, answer: str, hits) -> Grounded:
        lines = answer.split("\n")
        parsed = []  # per line: (bullet prefix, [sentence, ...])
        todo = []    # (line no., sentence no., plain text)
        for li, line in enumerate(lines):
            m = _BULLET.match(line)
            prefix = m.group(1) if m else ""
            sents = [s.group(0) for s in _SENTENCE.finditer(line[len(prefix):])]
            parsed.append((prefix, sents))
            for si, s in enumerate(sents):
                plain = _MARKERS_AT.sub("", s).strip()
                if len(self._tokens(plain)) >= MIN_KEY_TERMS:
                    todo.append((li, si, plain))
        if not todo:
            return Grounded(answer, "ok")

        vecs = self.windows.embed([p for _, _, p in todo])
        verdict: dict[tuple[int, int], str | None] = {}  # None = drop, str = new sentence
        dropped, recited, uncited = [], [], []
        for (li, si, plain), v in zip(todo, vecs):
            sent = parsed[li][1][si]
            cited = [int(n) for n in _MARKER.findall(sent) if 1 <= int(n) <= len(hits)]
            if not cited:  # never attach a citation the model didn't write
                verdict[(li, si)] = None
                dropped.append(plain)
                uncited.append(plain)
                continue
            scores = {i: self.support(plain, v, hits[i - 1].doc.page_content) for i in range(1, len(hits) + 1)}
            # Judged per page: up to 2 chunks of a page are retrieved, and both show as the same
            # source, so citing the "other" chunk of the right page is not an error.
            page = {i: hits[i - 1].url for i in scores}
            page_score: dict[str, float] = {}
            for i, sc in scores.items():
                page_score[page[i]] = max(page_score.get(page[i], 0.0), sc)
            ok = [i for i in dict.fromkeys(cited) if page_score[page[i]] >= self.min_support]
            if ok and len(ok) == len(set(cited)):
                continue  # every cited page supports it: untouched
            if not ok:  # re-point the model's citation to the best-supporting page, if any
                best = max(scores, key=scores.get)
                if scores[best] < self.min_support:
                    verdict[(li, si)] = None
                    dropped.append(plain)
                    continue
                ok = [best]
            verdict[(li, si)] = _with_markers(sent, ok)
            recited.append(plain)

        out = []
        for li, (prefix, sents) in enumerate(parsed):
            if not sents:
                out.append(lines[li])
                continue
            kept = [verdict.get((li, si), s) for si, s in enumerate(sents)]
            kept = [s for s in kept if s is not None]
            if kept:
                out.append(prefix + " ".join(kept))
        text = re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip()

        checked = len(todo)
        if len(dropped) == checked or not text:  # no supported sentence left
            path = "fallback"
        elif dropped:
            path = "trimmed"
        elif recited:
            path = "re-cited"
        else:
            path = "ok"
        return Grounded(text, path, checked, dropped, recited, uncited)


def _with_markers(sentence: str, hit_numbers: list[int]) -> str:
    """Replace a sentence's citation markers with the given ones, before its final punctuation."""
    body = _MARKERS_AT.sub("", sentence).rstrip()
    marks = "".join(f"[{n}]" for n in hit_numbers)
    if body and body[-1] in ".!?:;":
        return f"{body[:-1]} {marks}{body[-1]}"
    return f"{body} {marks}"


if __name__ == "__main__":
    import time

    from .config import get_settings
    from .store import FaissStore

    s = get_settings()
    store = FaissStore.load(s.index_dir, s.fastembed_model)
    t = time.perf_counter()
    idx = WindowIndex.build(store.docs, store.embedder)
    idx.save(s.index_dir)
    n = sum(len(v) for v in idx.vectors.values())
    print(f"{n} windows for {len(idx.vectors)} chunks in {time.perf_counter() - t:.1f}s "
          f"-> {s.index_dir / WINDOWS_FILE}")
