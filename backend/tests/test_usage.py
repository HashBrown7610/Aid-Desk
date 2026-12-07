from langchain_core.language_models.fake_chat_models import FakeListChatModel

from aiddesk.pipeline import CAPPED_MODE, AidDesk
from aiddesk.usage import DailyCap

Q = "When can I submit the FAFSA for 2027-28?"
LLM_ANSWER = '{"answer": "You can submit it from October 1 [1].", "confident": true, "used": [1]}'


class Day:
    def __init__(self, day="2026-12-07"):
        self.day = day

    def __call__(self):
        return self.day


def test_cap_counts_per_utc_day_and_resets():
    day = Day()
    cap = DailyCap(2, today=day)
    assert cap.take() and cap.take()
    assert not cap.take()
    assert cap.status()["reached"] and cap.status()["used"] == 2
    day.day = "2026-12-08"  # midnight UTC
    assert cap.take() and cap.status() == {"limit": 2, "used": 1, "reached": False,
                                           "day": "2026-12-08", "resets": "00:00 UTC"}


def test_zero_means_no_cap():
    cap = DailyCap(0)
    assert all(cap.take() for _ in range(1000))
    assert not cap.status()["reached"]


def test_answers_fall_back_to_extractive_once_the_cap_is_reached(store, settings):
    settings.llm_daily_cap = 1
    llm = FakeListChatModel(responses=[LLM_ANSWER])
    d = AidDesk(store, llm, "fake-llm", settings)
    assert d.current_mode == "fake-llm"
    first = d.ask(Q)
    assert first.mode.startswith("fake-llm") and first.status == "answered"

    calls = []
    d._generate = lambda *a, **k: calls.append(a)  # must not be reached past the cap
    second = d.ask(Q)
    assert calls == []
    assert second.mode == CAPPED_MODE == "extractive (daily cap)"
    assert second.status == "answered" and second.citations  # still cited, still gated
    assert d.current_mode == CAPPED_MODE


def test_handoffs_do_not_use_up_the_cap(store, settings):
    settings.llm_daily_cap = 1
    d = AidDesk(store, FakeListChatModel(responses=[LLM_ANSWER]), "fake-llm", settings)
    assert d.ask("Where can I park on campus?").status == "handoff"  # stopped at gate 1
    assert d.llm_cap.status()["used"] == 0
