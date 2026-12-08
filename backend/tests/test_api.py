import importlib

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(store, tmp_path, monkeypatch):
    store.save(tmp_path / "index")
    monkeypatch.setenv("AIDDESK_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("AIDDESK_LLM", "none")
    monkeypatch.setenv("ADMIN_PASSWORD", "staff")
    import aiddesk.api as api
    importlib.reload(api)
    with TestClient(api.app) as c:
        yield c


def test_health_reports_a_retired_llm_model(store, tmp_path, monkeypatch):
    store.save(tmp_path / "index")
    monkeypatch.setenv("AIDDESK_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("AIDDESK_LLM", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "test")  # ChatGroq is only constructed; nothing is called
    monkeypatch.setenv("AIDDESK_GROQ_MODEL", "llama-3.1-8b-instant")
    import aiddesk.llm
    monkeypatch.setattr(aiddesk.llm, "check_model",
                        lambda s: f"LLM model '{s.groq_model}' is not available on Groq (retired or no access)")
    import aiddesk.api as api
    importlib.reload(api)
    with TestClient(api.app) as c:
        h = c.get("/api/health").json()
    assert h["ok"] is False
    assert "llama-3.1-8b-instant" in h["error"] and "not available" in h["llm_error"]


def test_health(client):
    h = client.get("/api/health").json()
    assert h["ok"] and h["index"]["pages"] == 6 and h["admin_protected"]


def test_ask_answered_with_sources(client):
    r = client.post("/api/ask", json={"question": "What is DePaul's FAFSA school code?"}).json()
    assert r["status"] == "answered" and r["citations"][0]["url"].startswith("https://")
    assert isinstance(r["id"], int)


def test_ask_referral_has_structured_contact(client):
    r = client.post("/api/ask", json={"question": "Can I work off campus on an F-1 visa?"}).json()
    assert r["status"] == "referred"
    assert r["referrals"][0]["email"] == "iss@depaul.edu"


def test_handoff(client):
    r = client.post("/api/ask", json={"question": "How much does a parking permit cost at Lincoln Park?"}).json()
    assert r["status"] == "handoff" and r["handoff"]["phone"]


def test_llm_429_returns_friendly_handoff_not_an_error(client):
    import aiddesk.api as api
    from tests.test_pipeline import groq_429, raising_llm
    api.state["desk"].llm = raising_llm(groq_429())
    res = client.post("/api/ask", json={"question": "When can I submit the FAFSA for 2027-28?"})
    assert res.status_code == 200
    r = res.json()
    assert r["status"] == "handoff" and r["handoff_reason"] == "llm_unavailable"
    assert r["handoff"]["name"].startswith("Office of Financial Aid")
    assert "try again" in r["text"] and "Financial Aid staff" in r["text"]
    # provider internals never reach the browser
    assert "RateLimit" not in res.text and "429" not in res.text and "TPM" not in res.text
    # and it lands in the staff queue with its own reason
    rows = client.get("/api/admin/interactions", headers={"X-Admin-Password": "staff"}).json()["rows"]
    assert rows[0]["reason"] == "llm_unavailable"


def test_handoff_includes_support_portal_and_current_location(client):
    r = client.post("/api/ask", json={"question": "How much does a parking permit cost at Lincoln Park?"}).json()
    h = r["handoff"]
    assert h["portal"] == "https://my.depaul.edu/mydepaul/s/contact-support-public"
    assert "Lincoln Park" in h["location"] and "Loop" not in h["location"]
    # offices without a portal still send the key, so the frontend can check it safely
    iss = client.post("/api/ask", json={"question": "Can I work off campus on an F-1 visa?"}).json()
    assert iss["referrals"][0]["portal"] == ""


def test_validation(client):
    assert client.post("/api/ask", json={"question": ""}).status_code == 422


def test_admin_requires_password_and_feedback_escalates(client):
    r = client.post("/api/ask", json={"question": "How often are refunds processed?"}).json()
    client.post(f"/api/feedback/{r['id']}", json={"helpful": False})
    assert client.get("/api/admin/interactions").status_code == 401
    data = client.get("/api/admin/interactions", headers={"X-Admin-Password": "staff"}).json()
    assert data["stats"]["sent_to_staff"] == 1
    ok = client.patch(f"/api/admin/interactions/{r['id']}", json={"resolved": True, "staff_note": "ok"},
                      headers={"X-Admin-Password": "staff"})
    assert ok.status_code == 200
    data = client.get("/api/admin/interactions", headers={"X-Admin-Password": "staff"}).json()
    assert data["stats"]["open"] == 0


def test_ask_is_rate_limited_per_visitor_ip(client):
    me = {"X-Forwarded-For": "203.0.113.7"}  # Render's proxy appends the visitor's address
    for _ in range(10):
        assert client.post("/api/ask", json={"question": "When is the FAFSA deadline?"}, headers=me).status_code == 200
    r = client.post("/api/ask", json={"question": "When is the FAFSA deadline?"}, headers=me)
    assert r.status_code == 429
    assert "too quickly" in r.json()["detail"]
    assert 1 <= int(r.headers["Retry-After"]) <= 60
    # another visitor behind the same proxy is not affected
    other = {"X-Forwarded-For": "198.51.100.4"}
    assert client.post("/api/ask", json={"question": "When is the FAFSA deadline?"}, headers=other).status_code == 200


def test_rate_limit_cannot_be_dodged_with_a_fake_forwarded_for(client):
    # The client sends its own X-Forwarded-For; the proxy appends the real address after it.
    for i in range(10):
        h = {"X-Forwarded-For": f"10.9.9.{i}, 203.0.113.9"}
        assert client.post("/api/ask", json={"question": "When is the FAFSA deadline?"}, headers=h).status_code == 200
    h = {"X-Forwarded-For": "10.9.9.99, 203.0.113.9"}
    assert client.post("/api/ask", json={"question": "When is the FAFSA deadline?"}, headers=h).status_code == 429


def test_feedback_has_its_own_rate_limit(client):
    me = {"X-Forwarded-For": "203.0.113.8"}
    log_id = client.post("/api/ask", json={"question": "When is the FAFSA deadline?"}, headers=me).json()["id"]
    for _ in range(9):  # asking 10 times doesn't use up the feedback allowance
        client.post("/api/ask", json={"question": "When is the FAFSA deadline?"}, headers=me)
    for _ in range(10):
        assert client.post(f"/api/feedback/{log_id}", json={"helpful": True}, headers=me).status_code == 200
    assert client.post(f"/api/feedback/{log_id}", json={"helpful": True}, headers=me).status_code == 429


def test_health_and_log_show_the_daily_cap_fallback(client):
    import aiddesk.api as api
    from langchain_core.language_models.fake_chat_models import FakeListChatModel
    from aiddesk.usage import DailyCap
    desk = api.state["desk"]
    desk.llm, desk.mode = FakeListChatModel(responses=['{"answer": "x [1]", "confident": true, "used": [1]}']), "fake-llm"
    desk.llm_cap = DailyCap(0)
    assert client.get("/api/health").json()["llm_daily_cap"]["reached"] is False
    desk.llm_cap = DailyCap(1)
    desk.llm_cap.take()  # today's allowance used up
    h = client.get("/api/health").json()
    assert h["mode"] == "extractive (daily cap)" and h["ok"] is True
    assert h["llm_daily_cap"]["reached"] and h["llm_daily_cap"]["resets"] == "00:00 UTC"
    r = client.post("/api/ask", json={"question": "When can I submit the FAFSA for 2027-28?"}).json()
    assert r["status"] == "answered" and r["mode"] == "extractive (daily cap)"
    rows = client.get("/api/admin/interactions", headers={"X-Admin-Password": "staff"}).json()["rows"]
    assert rows[0]["mode"] == "extractive (daily cap)"


def test_health_has_no_cap_in_extractive_mode(client):
    assert client.get("/api/health").json()["llm_daily_cap"] is None


def test_health_shows_the_callers_own_rate_limit_ip_and_hop_count(client):
    h = client.get("/api/health", headers={"X-Forwarded-For": "6.6.6.6, 203.0.113.7"}).json()
    assert h["client"] == {"rate_limit_ip": "203.0.113.7", "forwarded_for_entries": 2, "trusted_proxy_hops": 1}
    assert client.get("/api/health").json()["client"]["forwarded_for_entries"] == 0
