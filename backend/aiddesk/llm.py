"""Chat model selection. Provider packages are optional and imported lazily, so the
app runs (in extractive mode) with none installed."""
from __future__ import annotations

import os

from langchain_core.language_models.chat_models import BaseChatModel

from .config import Settings


# Keep a slow provider from outlasting the frontend's 60 s request timeout. The SDKs already
# retry 429s/5xx with backoff `max_retries` times before raising.
TIMEOUT_S, MAX_RETRIES = 20, 2


def is_rate_limit(exc: BaseException) -> bool:
    """True for HTTP 429 from any provider SDK (Groq, OpenAI and Anthropic all expose status_code)."""
    return getattr(exc, "status_code", None) == 429 or "RateLimit" in type(exc).__name__


def retry_after(exc: BaseException) -> float | None:
    """Seconds the provider asked us to wait (Retry-After header), if it said."""
    try:
        return float(exc.response.headers["retry-after"])  # type: ignore[attr-defined]
    except Exception:
        return None


def get_chat_model(s: Settings) -> tuple[BaseChatModel | None, str]:
    """Return (model, label). model is None in extractive mode."""
    choice = s.llm_provider.lower()
    if choice == "none":
        return None, "extractive (no LLM)"

    candidates = ["groq", "openai", "anthropic"] if choice == "auto" else [choice]
    for provider in candidates:
        try:
            if provider == "groq" and os.environ.get("GROQ_API_KEY"):
                from langchain_groq import ChatGroq
                return (ChatGroq(model=s.groq_model, temperature=0, timeout=TIMEOUT_S, max_retries=MAX_RETRIES),
                        f"Groq · {s.groq_model}")
            if provider == "openai" and os.environ.get("OPENAI_API_KEY"):
                from langchain_openai import ChatOpenAI
                return (ChatOpenAI(model=s.openai_model, temperature=0, timeout=TIMEOUT_S, max_retries=MAX_RETRIES),
                        f"OpenAI · {s.openai_model}")
            if provider == "anthropic" and os.environ.get("ANTHROPIC_API_KEY"):
                from langchain_anthropic import ChatAnthropic
                return (ChatAnthropic(model=s.anthropic_model, temperature=0, timeout=TIMEOUT_S,
                                      max_retries=MAX_RETRIES), f"Anthropic · {s.anthropic_model}")
        except ImportError:
            continue
    return None, "extractive (no LLM key found)"
