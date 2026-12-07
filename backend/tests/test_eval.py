import json
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

from scripts.eval import RESULTS_DIR, ask_paced, results_path


def _result(rate_limited=False, retry_after=None, status="answered"):
    return SimpleNamespace(rate_limited=rate_limited, retry_after=retry_after, status=status)


class _Desk:
    def __init__(self, results):
        self.results, self.calls = list(results), 0

    def ask(self, q):
        self.calls += 1
        return self.results.pop(0)


def test_eval_retries_after_429_using_retry_after_then_backoff():
    desk = _Desk([_result(True, retry_after=7), _result(True), _result()])
    slept = []
    r = ask_paced(desk, "q", waits=(20, 40), sleep=slept.append, log=lambda *_: None)
    assert r.status == "answered" and desk.calls == 3
    assert slept == [7, 40]  # provider's Retry-After first, then the default for attempt 2


def test_eval_gives_up_after_the_last_retry():
    desk = _Desk([_result(True)] * 3)
    r = ask_paced(desk, "q", waits=(1, 1), sleep=lambda s: None, log=lambda *_: None)
    assert r.rate_limited and desk.calls == 3


def test_eval_does_not_wait_when_not_rate_limited():
    slept = []
    ask_paced(_Desk([_result()]), "q", sleep=slept.append, log=lambda *_: None)
    assert slept == []


def test_results_filename_has_timestamp_question_set_and_mode():
    now = datetime(2026, 12, 7, 9, 30, 5)
    groq = SimpleNamespace(llm=object(), mode="Groq · llama-3.1-8b-instant")
    extractive = SimpleNamespace(llm=None, mode="extractive (no LLM key found)")
    qfile = Path("scripts/eval_holdout.yaml")
    assert results_path(qfile, groq, now) == RESULTS_DIR / "20261207-093005_eval_holdout_groq-llama-3.1-8b-instant.json"
    assert results_path(qfile, extractive, now).name == "20261207-093005_eval_holdout_extractive.json"
    assert RESULTS_DIR.parts[-2:] == ("scripts", "results")


def test_result_row_keeps_raw_output_mode_and_grounding(desk):
    from scripts.eval import result_row
    r = desk.ask("When can I submit the FAFSA for 2027-28?")
    r.raw_output, r.grounding = '{"answer": "x [1]"}', {"path": "trimmed", "dropped": ["y"]}
    row = result_row({"q": "q", "expect": "answered"}, "answered", True, r, [], 0.0)
    assert row["raw_output"] == '{"answer": "x [1]"}'
    assert row["grounding"]["path"] == "trimmed" and row["mode"] == r.mode
    json.dumps(row)  # saved as JSON
