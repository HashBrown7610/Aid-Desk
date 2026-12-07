"""Chat model selection. Provider packages are optional and imported lazily, so the
app runs (in extractive mode) with none installed."""
from __future__ import annotations

import os

from langchain_core.language_models.chat_models import BaseChatModel

from .config import Settings


# Keep a slow provider from outlasting the frontend's 60 s request timeout. The SDKs already
# retry 429s/5xx with backoff `max_retries` times before raising.
TIMEOUT_S, MAX_RETRIES = 20, 2


# A cited 2-5 sentence answer in JSON is ~200-300 tokens. The cap stops a runaway reply from
# eating the free tier's per-minute token budget.
MAX_TOKENS = 1024


def is_reasoning_model(model: str) -> bool:
    return "gpt-oss" in model


def groq_reasoning_kwargs(s: Settings) -> dict:
    """gpt-oss: low effort, and reasoning hidden so `content` is only the final answer
    (the pipeline also strips any <think> block, for models that inline their reasoning)."""
    if not is_reasoning_model(s.groq_model):
        return {}
    return {"reasoning_effort": s.groq_reasoning_effort or "low", "reasoning_format": "hidden"}


def check_model(s: Settings, client=None) -> str | None:
    """Return a readable error if the configured Groq model can't be used (retired, no access,
    bad key), else None. Listing models is free: it spends no tokens."""
    if s.llm_provider.lower() not in {"auto", "groq"} or not os.environ.get("GROQ_API_KEY"):
        return None
    try:
        if client is None:
            import groq
            client = groq.Groq(timeout=10, max_retries=1)
        ids = sorted(m.id for m in client.models.list().data)
    except Exception as e:
        return f"Couldn't reach Groq to check the model ({type(e).__name__}). Answers will hand off to staff."
    if s.groq_model in ids:
        return None
    chat = [i for i in ids if not any(x in i for x in ("whisper", "guard", "orpheus", "tts"))]
    return (f"LLM model '{s.groq_model}' is not available on Groq (retired or no access), so every "
            f"question will hand off to staff. Set AIDDESK_GROQ_MODEL to one of: {', '.join(chat)}.")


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
                return ChatGroq(model=s.groq_model, temperature=0, timeout=TIMEOUT_S, max_retries=MAX_RETRIES,
                                max_tokens=MAX_TOKENS, **groq_reasoning_kwargs(s)), f"Groq · {s.groq_model}"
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
