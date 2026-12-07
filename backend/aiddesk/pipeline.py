"""The answer pipeline: privacy guard -> office router -> retrieval -> confidence gate ->
grounded generation -> second confidence gate -> handoff / referral decoration.

    from aiddesk.pipeline import AidDesk
    desk = AidDesk.from_settings()
    result = desk.ask("When is the FAFSA priority deadline?")
"""
from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field
from typing import Literal, Protocol

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.prompts import ChatPromptTemplate

from .config import Settings, get_settings
from .grounding import Grounded, Grounder, WindowIndex
from .llm import get_chat_model, is_rate_limit, retry_after
from .offices import FINANCIAL_AID, Office, route
from .safety import is_account_specific, redact
from .store import FaissStore, Hit
from .usage import DailyCap

Status = Literal["answered", "handoff", "referred"]
CAPPED_MODE = "extractive (daily cap)"
GROUNDING_FALLBACK_MODE = "extractive (grounding fallback)"


class Retriever(Protocol):  # anything with this shape can replace FaissStore (e.g. DocuMind)
    def search(self, query: str, k: int = 5) -> list[Hit]: ...


@dataclass
class Citation:
    n: int
    title: str
    url: str


@dataclass
class Result:
    status: Status
    text: str
    question: str                         # redacted question (safe to log)
    citations: list[Citation] = field(default_factory=list)
    referrals: list[Office] = field(default_factory=list)
    handoff_office: Office | None = None
    handoff_reason: str | None = None     # low_retrieval | model_unsure | account_specific | referral | llm_unavailable
    top_score: float = 0.0
    pii_redacted: bool = False
    mode: str = ""
    error: str | None = None              # internal only (LLM failure detail); never sent to the browser
    rate_limited: bool = False            # the LLM failure was a 429, so a retry later can succeed
    retry_after: float | None = None      # seconds the provider asked us to wait, if it said
    raw_output: str | None = None         # internal only: the model's raw reply, for tracing in the eval
    grounding: dict | None = None         # internal only: grounding-check outcome (path, dropped, re-cited)

    @property
    def show_handoff(self) -> bool:
        return self.handoff_office is not None


@dataclass
class Generated:
    text: str                             # renumbered answer
    confident: bool
    cites: list[Citation]
    raw: str = ""
    grounding: Grounded | None = None
    grounding_ms: float = 0.0


HANDOFF_COPY = {
    "low_retrieval": "I couldn't find this in the public DePaul financial aid pages I index, so I won't guess.",
    "model_unsure": "The pages I found don't clearly answer this, so I won't guess.",
    "account_specific": "This depends on your own aid record, which only Financial Aid staff can look up.",
    "llm_unavailable": "I can't answer right now. Please try again in a minute, or contact Financial Aid staff.",
}

SYSTEM_PROMPT = """You are AidDesk, an UNOFFICIAL demo assistant that answers general (Tier 1) questions \
about financial aid at DePaul University using ONLY the numbered context passages provided.

Rules:
- Use only facts stated in the context. Never use outside knowledge, never invent dates, amounts, \
forms, or policies.
- Never define or explain a term from general knowledge (e.g. what "half-time" or "verification" \
means in general). Only state what the passages say about it; if they give numbers, give those numbers.
- Keep every condition and qualifier the passage attaches to a fact: who it applies to, and when or \
"only if" it happens (e.g. "if you have a balance due", "no disbursement below half-time"). Never \
soften a definite statement: if the passage says something will not happen, do not write "may".
- Put the citation right after the sentence or bullet it supports, e.g. "Refunds are processed \
weekly [2]." Every factual sentence gets its own citation; never group citations at the end.
- If a passage is about a specific aid or academic year (e.g. 2026-27), say that year in your answer. \
If the student asks about a different year than the passage covers, say which year the passage is \
about and set "confident" to false.
- If the context does not contain the answer, or only partly answers it, set "confident" to false.
- Keep answers short: 2-5 sentences or a short bulleted list. Plain, friendly language.
- Never ask for or repeat personal information (SSN, student ID, account details).
- You cannot see any student's records. When a student asks about their own aid or account \
("why was my grant reduced?", "where is my refund?"), never state anything about their account or \
say why something happened to them: do not write "your grant was reduced because...". Give only the \
general rule from the passages, in general terms ("A Pell Grant can be reduced if..."). Staff \
contact details are shown separately for their specific case.

Reply with a single JSON object and nothing else:
{{"answer": "<markdown answer with [n] citations>", "confident": true|false, "used": [<passage numbers>]}}"""

USER_PROMPT = "Context passages:\n\n{context}\n\nStudent question: {question}{note}"

# Added to the question when safety.is_account_specific() matched, so the model knows the rule
# about the student's own record applies to this question.
ACCOUNT_NOTE = ("\n\n(This question is about the student's own record, which you cannot see. "
                "Answer with the general rule in general terms only.)")

_STOP = set("""a an the is are was were be been do does did i me my we our you your it its of to in on for
and or with at by from as how what when where which who why can could should would will about this that
there their they any if not no yes get go depaul university hasn haven didn isn don doesn wasn
yet still much many need want know tell please also just really
lincoln park loop campus chicago student students""".split())  # campus names match everything


# Casual wording. Chat spellings and abbreviations map to the real word, so "wen is the fafsa
# due for next yr" is checked as "when ... year". Filler words carry no topic and are ignored.
# Nothing is ignored for being absent from the pages: "parking" still counts against coverage.
CHAT_SPELLINGS = {
    "wen": "when", "wat": "what", "wats": "what", "whats": "what", "hw": "how", "r": "are",
    "u": "you", "ur": "your", "yr": "year", "yrs": "years", "hr": "hour", "hrs": "hours",
    "qtr": "quarter", "sem": "semester", "thru": "through", "abt": "about", "b4": "before",
    "bc": "because", "cuz": "because", "bcuz": "because", "pls": "please", "plz": "please",
    "dont": "don't", "doesnt": "doesn't", "didnt": "didn't", "cant": "can't", "wont": "won't",
    "isnt": "isn't", "hasnt": "hasn't", "havent": "haven't", "wasnt": "wasn't", "im": "i'm",
    "ive": "i've", "depauls": "depaul", "doc": "document", "docs": "documents",
    "info": "information", "max": "maximum", "govt": "government", "dept": "department",
    "undergrad": "undergraduate", "undergrads": "undergraduates", "grad": "graduate",
    "grads": "graduates", "gonna": "going", "wanna": "want",
}
_CHAT_WORD = re.compile(r"\b(" + "|".join(map(re.escape, CHAT_SPELLINGS)) + r")\b")
FILLER = set("""hey hello thanks thank thx lol lmao omg okay umm btw idk tho though yeah guys
basically actually literally kinda sorta pretty gotta going some every each once enough than
then very too own other such into out over again ever even soon maybe anyone someone something
anything thing things stuff way got have has had through""".split())


def normalize_chat(text: str) -> str:
    """Lower-case and expand chat spellings ("wen" -> "when", "yr" -> "year")."""
    return _CHAT_WORD.sub(lambda m: CHAT_SPELLINGS[m.group(1)], text.lower())


def _stem(w: str) -> str:
    return re.sub(r"(ing|ed|es|s)$", "", w) if len(w) > 4 else w


def _tokens(text: str) -> set[str]:
    """Content words, lightly stemmed ("refunds"/"refund", "processed"/"process")."""
    return {_stem(w) for w in re.findall(r"[a-z0-9]+", normalize_chat(text))
            if w not in _STOP and w not in FILLER and len(w) > 2}


class AidDesk:
    def __init__(self, retriever: Retriever, llm: BaseChatModel | None, mode: str, settings: Settings,
                 windows: WindowIndex | None = None):
        self.retriever, self.llm, self.mode, self.s = retriever, llm, mode, settings
        self.llm_cap = DailyCap(settings.llm_daily_cap)  # protects the Groq free-tier quota
        # Grounding check needs an embedder; a retriever without one (e.g. DocuMind) skips it.
        embedder = getattr(retriever, "embedder", None)
        self.grounder = None
        if settings.grounding and embedder is not None:
            self.grounder = Grounder(windows or WindowIndex(embedder), settings.grounding_min_support,
                                     settings.grounding_min_overlap, _tokens)
        self.prompt = ChatPromptTemplate.from_messages([("system", SYSTEM_PROMPT), ("human", USER_PROMPT)])

    @classmethod
    def from_settings(cls, s: Settings | None = None) -> "AidDesk":
        s = s or get_settings()
        store = FaissStore.load(s.index_dir, s.fastembed_model)
        s.embedder = store.meta["embedder"]  # threshold must match how the index was built
        llm, mode = get_chat_model(s)
        return cls(store, llm, mode, s, WindowIndex.load(s.index_dir, store.embedder))

    @property
    def current_mode(self) -> str:
        """What answers use right now: the LLM, or extractive once today's LLM cap is used up."""
        if self.llm is not None and self.llm_cap.status()["reached"]:
            return CAPPED_MODE
        return self.mode

    # ------------------------------------------------------------------------------
    def ask(self, raw_question: str) -> Result:
        question, had_pii = redact(raw_question.strip())
        r = route(question)

        if r.refer_only:
            office = r.referrals[0]
            text = (f"That one is handled by **{office.name}**, not Financial Aid. "
                    f"They take care of {office.handles}.")
            return Result("referred", text, question, referrals=r.referrals, handoff_reason="referral",
                          pii_redacted=had_pii, mode=self.current_mode)

        # Two-in-one ("I-20 signature and also when do refunds come out?"): answer only the aid
        # part here; the other office's part is covered by its referral card (r.referrals).
        aid_q = r.aid_part or question
        hits = self.retriever.search(aid_q, self.s.top_k)
        top = hits[0].score if hits else 0.0
        if not self._retrieval_confident(aid_q, hits):
            return self._handoff("low_retrieval", question, top, had_pii, r.referrals, self.current_mode)

        # Only questions that passed gate 1 reach the LLM, so only they count towards the cap.
        use_llm = self.llm is not None and self.llm_cap.take()
        mode = self.mode if use_llm or self.llm is None else CAPPED_MODE
        raw, grounding = None, None
        if use_llm:
            try:
                g = self._generate(aid_q, hits, own_record=is_account_specific(question))
            except Exception as e:  # rate limit (429), timeout, outage: hand off, never crash
                res = self._handoff("llm_unavailable", question, top, had_pii, r.referrals, mode)
                res.error, res.rate_limited = f"{type(e).__name__}: {e}"[:300], is_rate_limit(e)
                res.retry_after = retry_after(e)
                return res
            raw = g.raw
            if g.grounding is not None:
                grounding = {"path": g.grounding.path, "checked": g.grounding.checked,
                             "dropped": g.grounding.dropped, "recited": g.grounding.recited,
                             "uncited": g.grounding.uncited,
                             "ms": round(g.grounding_ms, 1)}
            if g.grounding is not None and g.grounding.path == "fallback":
                # no supported sentence left: quote the passages instead (gate 2 hands off if
                # the extractive answer fails its own checks)
                text, confident, cites = self._extractive(aid_q, hits)
                mode = GROUNDING_FALLBACK_MODE
            else:
                text, confident, cites = g.text, g.confident, g.cites
                if g.grounding is not None:
                    mode = f"{mode} (grounding: {g.grounding.path})"
        else:
            text, confident, cites = self._extractive(aid_q, hits)
        if not confident or not cites:
            res = self._handoff("model_unsure", question, top, had_pii, r.referrals, mode)
            res.raw_output, res.grounding = raw, grounding
            return res

        res = Result("answered", text, question, citations=cites, referrals=r.referrals,
                     top_score=top, pii_redacted=had_pii, mode=mode, raw_output=raw, grounding=grounding)
        if is_account_specific(question):
            res.handoff_office, res.handoff_reason = FINANCIAL_AID, "account_specific"
        return res

    # ------------------------------------------------------------------------------
    @staticmethod
    def coverage(question: str, hits: list[Hit], n: int = 3) -> float:
        """Share of the question's key terms that appear in the top-n passages."""
        q = _tokens(question)
        if not q:
            return 0.0
        found = set().union(*(_tokens(h.doc.page_content) for h in hits[:n])) if hits else set()
        return len(q & found) / len(q)

    def _retrieval_confident(self, question: str, hits: list[Hit]) -> bool:
        if not hits or hits[0].score < self.s.min_score:
            return False
        if hits[0].score >= self.s.high_score:
            return True
        return self.coverage(question, hits) >= self.s.min_coverage

    def _handoff(self, reason: str, question: str, top: float, had_pii: bool, referrals: list[Office],
                 mode: str) -> Result:
        return Result("handoff", HANDOFF_COPY[reason], question, referrals=referrals,
                      handoff_office=FINANCIAL_AID, handoff_reason=reason, top_score=top,
                      pii_redacted=had_pii, mode=mode)

    @staticmethod
    def _renumber(text: str, used: list[int], hits: list[Hit]) -> tuple[str, list[Citation]]:
        """Map the model's passage numbers to a compact 1..m list of distinct pages."""
        url_to_n: dict[str, int] = {}
        cites: list[Citation] = []
        remap: dict[int, int] = {}
        for i in used:
            if not 1 <= i <= len(hits):
                continue
            h = hits[i - 1]
            if h.url not in url_to_n:
                url_to_n[h.url] = len(cites) + 1
                cites.append(Citation(url_to_n[h.url], h.title, h.url))
            remap[i] = url_to_n[h.url]

        def sub(m: re.Match) -> str:
            nums = [int(x) for x in re.findall(r"\d+", m.group(0))]
            mapped = sorted({remap[n] for n in nums if n in remap})
            return "".join(f"[{n}]" for n in mapped)

        text = re.sub(r"\[\d+(?:\s*,\s*\d+)*\]", sub, text)
        return tidy_citations(text), cites

    def _generate(self, question: str, hits: list[Hit], own_record: bool = False) -> Generated:
        context = "\n\n".join(
            f"[{i}] {h.title} ({h.url})\n{h.doc.page_content}" for i, h in enumerate(hits, 1)
        )
        msg = (self.prompt | self.llm).invoke(
            {"context": context, "question": question, "note": ACCOUNT_NOTE if own_record else ""})
        # Only the final answer is parsed. Reasoning that arrives separately
        # (additional_kwargs["reasoning_content"]) is ignored, and reasoning a model inlines as
        # <think>...</think> is removed first, so JSON-looking text inside it can never be used.
        raw = msg.content if isinstance(msg.content, str) else "".join(
            p.get("text", "") for p in msg.content if isinstance(p, dict) and p.get("type", "text") == "text")
        full_raw = raw
        raw = _THINK.sub("", raw)
        data = _parse_json(raw)
        if not data:
            return Generated("", False, [], raw=full_raw)
        answer = tidy_citations(normalize_citations(str(data.get("answer", "")).strip()))
        confident = bool(data.get("confident")) and bool(answer)
        grounded, ms = None, 0.0
        if confident and self.grounder is not None:
            t0 = time.perf_counter()
            grounded = self.grounder.check(answer, hits)
            ms = (time.perf_counter() - t0) * 1000
            if grounded.path != "fallback":
                answer = grounded.text
        # Every [n] in the text counts as used (in order of appearance), plus any extra the model
        # listed: a marker missing from "used" used to be silently deleted by _renumber.
        in_text = [int(x) for x in re.findall(r"\[(\d+)\]", answer)]
        listed = [] if grounded is not None else [int(x) for x in data.get("used", []) if str(x).isdigit()]
        used = list(dict.fromkeys(in_text + listed))
        text, cites = self._renumber(answer, used, hits)
        return Generated(text, confident, cites, raw=full_raw, grounding=grounded, grounding_ms=ms)

    def _extractive(self, question: str, hits: list[Hit]) -> tuple[str, bool, list[Citation]]:
        """No-LLM mode: quote the most relevant sentences, still cited and still gated.

        A quote is one sentence, or a sentence plus the one right before it in the same chunk
        when the pair shares more key words with the question than either sentence alone
        ("...complete the FAFSA online. DePaul's university code is 001671."). Either way it
        needs at least 2 shared key words. This runs only after gate 1 has passed."""
        q = _tokens(question)
        scored = []  # (rank, overlap, passage no., sentence ids, text)
        for i, h in enumerate(hits[:3], 1):
            body = h.doc.page_content.split("\n", 1)[-1]  # drop the title prefix
            sents = [s.strip(" •") for s in re.split(r"(?<=[.!?])\s+|\n+", body)]
            sents = [s if 30 <= len(s) <= 400 else None for s in sents]  # keep positions
            toks = [_tokens(s) & q if s else set() for s in sents]
            for j, sent in enumerate(sents):
                if not sent:
                    continue
                if toks[j]:
                    scored.append((len(toks[j]) + h.score, len(toks[j]), i, {j}, sent))
                if j and sents[j - 1]:  # only the sentence directly before, same chunk
                    pair = toks[j - 1] | toks[j]
                    if len(pair) > max(len(toks[j - 1]), len(toks[j])):
                        scored.append((len(pair) + h.score, len(pair), i, {j - 1, j},
                                       f"{sents[j - 1]} {sent}"))
        scored.sort(key=lambda t: -t[0])
        picked, used = [], set()
        for cand in scored:  # don't quote the same sentence twice (alone and in a pair)
            ids = {(cand[2], j) for j in cand[3]}
            if ids & used:
                continue
            picked.append(cand)
            used |= ids
            if len(picked) == 3:
                break
        if not picked or picked[0][1] < 2:
            return "", False, []
        lines = [f"- {text} [{i}]" for _, _, i, _, text in picked]
        text = "Here's what the official pages say:\n\n" + "\n".join(lines)
        text, cites = self._renumber(text, [c[2] for c in picked], hits)
        return text, True, cites


# Models write citations in other bracket styles: 【1】, ［1］, 〔1〕, and gpt-oss's 【1†L3-L5】.
_ODD_CITE = re.compile(r"[【［〔〖]\s*(\d+(?:\s*[,，、]\s*\d+)*)[^】］〕〗\n]{0,40}[】］〕〗]")
_DAGGER_CITE = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)†[^\]\n]{0,40}\]")
_CITE_RUN = re.compile(r"\[\d+\](?:[ \t]*\[\d+\])+")


def normalize_citations(text: str) -> str:
    """Rewrite any bracket style the model used as plain [n] / [n, m] markers."""
    fix = lambda m: "[" + ", ".join(re.findall(r"\d+", m.group(1))) + "]"  # noqa: E731
    return _DAGGER_CITE.sub(fix, _ODD_CITE.sub(fix, text))


def tidy_citations(text: str) -> str:
    """[1][1][2] -> [1][2]; and a citation left alone on the last line joins the sentence above."""
    def dedupe(m: re.Match) -> str:
        seen = dict.fromkeys(re.findall(r"\[\d+\]", m.group(0)))
        return "".join(seen)
    text = _CITE_RUN.sub(dedupe, text)
    return re.sub(r"\s*\n\s*((?:\[\d+\])+)\s*$", r" \1", text)


_THINK = re.compile(r"<think>.*?(</think>|$)", re.S | re.I)  # an unclosed block drops the rest


def _parse_json(raw: str) -> dict | None:
    raw = raw.strip()
    raw = re.sub(r"^```(?:json)?|```$", "", raw, flags=re.M).strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", raw, re.S)
        if m:
            try:
                return json.loads(m.group(0))
            except json.JSONDecodeError:
                return None
    return None
