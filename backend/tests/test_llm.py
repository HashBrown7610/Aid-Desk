from types import SimpleNamespace

from aiddesk.config import Settings
from aiddesk.llm import check_model, groq_reasoning_kwargs


def _client(ids=None, exc=None):
    def list_models():
        if exc:
            raise exc
        return SimpleNamespace(data=[SimpleNamespace(id=i) for i in ids])
    return SimpleNamespace(models=SimpleNamespace(list=list_models))


def _settings(model="openai/gpt-oss-20b", **kw):
    return Settings(llm_provider="groq", groq_model=model, **kw)


def test_default_groq_model_is_gpt_oss_120b(monkeypatch):
    monkeypatch.delenv("AIDDESK_GROQ_MODEL", raising=False)
    assert Settings().groq_model == "openai/gpt-oss-120b"


def test_reasoning_is_low_and_hidden_for_gpt_oss_only():
    assert groq_reasoning_kwargs(_settings()) == {"reasoning_effort": "low", "reasoning_format": "hidden"}
    assert groq_reasoning_kwargs(_settings("qwen/qwen3.8-27b")) == {}


def test_check_model_ok_when_model_is_listed(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test")
    assert check_model(_settings(), _client(["openai/gpt-oss-20b", "whisper-large-v3"])) is None


def test_check_model_names_a_retired_model_and_suggests_chat_models(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test")
    err = check_model(_settings("llama-3.1-8b-instant"),
                      _client(["openai/gpt-oss-20b", "whisper-large-v3", "meta-llama/llama-prompt-guard-2-22m"]))
    assert "llama-3.1-8b-instant" in err and "not available" in err and "openai/gpt-oss-20b" in err
    assert "whisper" not in err and "guard" not in err


def test_check_model_reports_unreachable_groq(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test")
    assert "Couldn't reach Groq" in check_model(_settings(), _client(exc=ConnectionError("down")))


def test_check_model_skipped_without_a_groq_key(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    assert check_model(_settings(), _client(exc=AssertionError("must not be called"))) is None
