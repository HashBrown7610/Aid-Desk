"""A small FAISS vector store: cosine similarity via normalized inner product.

Kept deliberately thin (no langchain-community dependency, which is being sunset) so it
is easy to swap for another retriever, e.g. a DocuMind pipeline: anything with a
`search(query, k) -> list[Hit]` method works with `aiddesk.pipeline`.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import faiss
import numpy as np
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings

from .embeddings import FastEmbedEmbeddings, TfidfEmbeddings


@dataclass
class Hit:
    doc: Document
    score: float

    @property
    def url(self) -> str:
        return self.doc.metadata.get("url", "")

    @property
    def title(self) -> str:
        return self.doc.metadata.get("title", self.url)


def _normalize(m: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(m, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return (m / norms).astype("float32")


class FaissStore:
    def __init__(self, index: faiss.Index, docs: list[Document], embedder: Embeddings, meta: dict):
        self.index, self.docs, self.embedder, self.meta = index, docs, embedder, meta

    # ---- build / persist ------------------------------------------------------
    @classmethod
    def build(cls, docs: list[Document], embedder: Embeddings) -> "FaissStore":
        texts = [d.page_content for d in docs]
        if isinstance(embedder, TfidfEmbeddings) and embedder.vectorizer is None:
            embedder.fit(texts)
        vecs = _normalize(np.array(embedder.embed_documents(texts), dtype="float32"))
        index = faiss.IndexFlatIP(vecs.shape[1])
        index.add(vecs)
        meta = {
            "embedder": getattr(embedder, "name", type(embedder).__name__),
            "model": getattr(embedder, "model_name", None),
            "dim": int(vecs.shape[1]),
            "chunks": len(docs),
            "pages": len({d.metadata.get("url") for d in docs}),
            "built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        return cls(index, docs, embedder, meta)

    def save(self, path: Path) -> None:
        path.mkdir(parents=True, exist_ok=True)
        faiss.write_index(self.index, str(path / "index.faiss"))
        with open(path / "docs.jsonl", "w", encoding="utf-8") as f:
            for d in self.docs:
                f.write(json.dumps({"text": d.page_content, "metadata": d.metadata}, ensure_ascii=False) + "\n")
        (path / "meta.json").write_text(json.dumps(self.meta, indent=2))
        if hasattr(self.embedder, "save"):
            self.embedder.save(path)

    @classmethod
    def load(cls, path: Path, fastembed_model: str | None = None) -> "FaissStore":
        meta = json.loads((path / "meta.json").read_text())
        index = faiss.read_index(str(path / "index.faiss"))
        docs = []
        with open(path / "docs.jsonl", encoding="utf-8") as f:
            for line in f:
                row = json.loads(line)
                docs.append(Document(page_content=row["text"], metadata=row["metadata"]))
        if meta["embedder"] == "tfidf":
            embedder: Embeddings = TfidfEmbeddings.load(path)
        else:
            embedder = FastEmbedEmbeddings(meta.get("model") or fastembed_model or "BAAI/bge-small-en-v1.5")
        return cls(index, docs, embedder, meta)

    @staticmethod
    def exists(path: Path) -> bool:
        return (path / "index.faiss").exists() and (path / "meta.json").exists()

    # ---- query ----------------------------------------------------------------
    def search(self, query: str, k: int = 5) -> list[Hit]:
        q = _normalize(np.array([self.embedder.embed_query(query)], dtype="float32"))
        scores, ids = self.index.search(q, min(k * 3, len(self.docs)))
        hits, seen = [], {}
        for score, i in zip(scores[0], ids[0]):
            if i < 0:
                continue
            doc = self.docs[i]
            url = doc.metadata.get("url")
            # allow at most 2 chunks per page so citations stay diverse
            if seen.get(url, 0) >= 2:
                continue
            seen[url] = seen.get(url, 0) + 1
            hits.append(Hit(doc, float(score)))
            if len(hits) == k:
                break
        return hits
