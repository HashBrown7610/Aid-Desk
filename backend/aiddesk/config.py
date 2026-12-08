"""Runtime settings, read from environment variables (Streamlit secrets are copied
into the environment by app.py, so either works)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

try:  # backend/.env for local development
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except ImportError:
    pass


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


@dataclass
class Settings:
    data_dir: Path = field(default_factory=lambda: Path(_env("AIDDESK_DATA_DIR", str(ROOT / "data"))))
    sources_file: Path = field(default_factory=lambda: ROOT / "sources.yaml")

    # "fastembed" (BAAI/bge-small-en-v1.5, ~130 MB ONNX, no torch) or "tfidf" (offline, tests)
    embedder: str = field(default_factory=lambda: _env("AIDDESK_EMBEDDER", "fastembed"))
    fastembed_model: str = field(default_factory=lambda: _env("AIDDESK_FASTEMBED_MODEL", "BAAI/bge-small-en-v1.5"))

    chunk_size: int = 900
    chunk_overlap: int = 150
    top_k: int = 5

    # Confidence gate: the best retrieved chunk must score at least this (cosine similarity).
    # Scales differ per embedder; tune with `python -m scripts.eval`.
    min_score_fastembed: float = field(default_factory=lambda: float(_env("AIDDESK_MIN_SCORE_FASTEMBED", "0.70")))
    min_score_tfidf: float = field(default_factory=lambda: float(_env("AIDDESK_MIN_SCORE_TFIDF", "0.12")))
    # Above this score the match is trusted on similarity alone.
    high_score_fastembed: float = field(default_factory=lambda: float(_env("AIDDESK_HIGH_SCORE_FASTEMBED", "0.85")))
    high_score_tfidf: float = field(default_factory=lambda: float(_env("AIDDESK_HIGH_SCORE_TFIDF", "0.40")))
    # Between min and high, at least this share of the question's key terms must appear in
    # the retrieved passages (catches "Lincoln Park parking" matching "Lincoln Park campus").
    min_coverage: float = field(default_factory=lambda: float(_env("AIDDESK_MIN_COVERAGE", "0.5")))

    # Post-generation grounding check (aiddesk/grounding.py): each LLM sentence must be supported
    # by a retrieved passage (window similarity >= min_support, key-term overlap >= min_overlap,
    # all numbers present). Tuned on the Dec 2026 eval sentences; see README KNOWN_ISSUES.
    grounding: bool = field(default_factory=lambda: _env("AIDDESK_GROUNDING", "on").lower() not in {"0", "off", "false", "no"})
    grounding_min_support_fastembed: float = field(
        default_factory=lambda: float(_env("AIDDESK_GROUNDING_MIN_SUPPORT_FASTEMBED", "0.80")))
    grounding_min_support_tfidf: float = field(
        default_factory=lambda: float(_env("AIDDESK_GROUNDING_MIN_SUPPORT_TFIDF", "0.30")))
    grounding_min_overlap: float = field(default_factory=lambda: float(_env("AIDDESK_GROUNDING_MIN_OVERLAP", "0.40")))

    # LLM provider: auto picks the first key it finds (groq > openai > anthropic);
    # "none" forces extractive mode (no LLM, still cited, still gated).
    llm_provider: str = field(default_factory=lambda: _env("AIDDESK_LLM", "auto"))
    # Groq retires models; /api/health reports it if this one is gone. List what your key can
    # use with: python -c "import groq; print([m.id for m in groq.Groq().models.list().data])"
    groq_model: str = field(default_factory=lambda: _env("AIDDESK_GROQ_MODEL", "openai/gpt-oss-120b"))
    # Reasoning models (gpt-oss) think before answering; "low" keeps a Tier 1 answer fast and
    # cheap on tokens. Only sent to models that accept it.
    groq_reasoning_effort: str = field(default_factory=lambda: _env("AIDDESK_GROQ_REASONING_EFFORT", "low"))
    openai_model: str = field(default_factory=lambda: _env("AIDDESK_OPENAI_MODEL", "gpt-4o-mini"))
    anthropic_model: str = field(default_factory=lambda: _env("AIDDESK_ANTHROPIC_MODEL", "claude-haiku-4-5"))

    admin_password: str = field(default_factory=lambda: _env("ADMIN_PASSWORD"))
    # Requests per minute per visitor IP on /api/ask and /api/feedback (each counted separately).
    # Guards the Groq free-tier quota on the public deploy; 0 turns it off.
    rate_limit_per_min: int = field(default_factory=lambda: int(_env("AIDDESK_RATE_LIMIT_PER_MIN", "10")))
    # Proxies in front of the app that append to X-Forwarded-For (Render: 3, measured Dec 2026;
    # check /api/health -> client after changing hosts). The visitor IP is
    # the entry this many places from the right; 0 ignores the header (no proxy).
    trusted_proxy_hops: int = field(default_factory=lambda: int(_env("AIDDESK_TRUSTED_PROXY_HOPS", "1")))
    # LLM calls allowed per UTC day (Groq free tier: 1,000 requests/day). Past it, answers fall
    # back to extractive mode until midnight UTC. 0 = no cap.
    llm_daily_cap: int = field(default_factory=lambda: int(_env("AIDDESK_LLM_DAILY_CAP", "800")))

    @property
    def index_dir(self) -> Path:
        return self.data_dir / "index"

    @property
    def db_path(self) -> Path:
        return self.data_dir / "aiddesk.db"

    @property
    def grounding_min_support(self) -> float:
        return self.grounding_min_support_tfidf if self.embedder == "tfidf" else self.grounding_min_support_fastembed

    @property
    def min_score(self) -> float:
        return self.min_score_tfidf if self.embedder == "tfidf" else self.min_score_fastembed

    @property
    def high_score(self) -> float:
        return self.high_score_tfidf if self.embedder == "tfidf" else self.high_score_fastembed


def get_settings() -> Settings:
    return Settings()
