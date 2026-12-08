"""HTTP API for the React frontend.

    uvicorn aiddesk.api:app --reload --port 8000
    docs: http://localhost:8000/docs
"""
from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from . import __version__
from .config import get_settings
from .escalations import Log
from .llm import check_model
from .pipeline import AidDesk, Result
from .ratelimit import MESSAGE as RATE_LIMIT_MESSAGE, RateLimiter, client_ip, retry_after_header
from .store import FaissStore

settings = get_settings()
state: dict = {"desk": None, "log": None, "error": None, "llm_error": None}
limiter = RateLimiter(settings.rate_limit_per_min)

COMMON_QUESTIONS = [
    {"topic": "FAFSA", "q": "When can I submit the FAFSA for next year?"},
    {"topic": "FAFSA", "q": "What is DePaul's FAFSA school code?"},
    {"topic": "Enrollment", "q": "How many credit hours count as full-time for graduate aid?"},
    {"topic": "Payout", "q": "How is my financial aid paid out?"},
    {"topic": "Documents", "q": "What happens if my FAFSA is selected for verification?"},
    {"topic": "Payout", "q": "How often are refunds processed?"},
    {"topic": "Other offices", "q": "How do I request an official transcript?"},
    {"topic": "Other offices", "q": "Can I work off campus on an F-1 visa?"},
]


@asynccontextmanager
async def lifespan(_: FastAPI):
    state["log"] = Log(settings.db_path)
    try:
        if not FaissStore.exists(settings.index_dir) and os.environ.get("AIDDESK_AUTO_INGEST", "").lower() in {
            "1", "true", "yes"}:
            from .ingest import main as ingest_main
            ingest_main([])
        if FaissStore.exists(settings.index_dir):
            state["desk"] = AidDesk.from_settings(settings)
            if state["desk"].llm is not None:  # a retired model would silently hand off everything
                state["llm_error"] = check_model(settings)
        else:
            state["error"] = "No index yet. Run `python -m aiddesk.ingest`."
    except Exception as e:  # keep the API up so /api/health can report the problem
        state["error"] = f"Failed to load index: {e}"
    yield


app = FastAPI(title="AidDesk API", version=__version__, lifespan=lifespan,
              description="Unofficial demo. Not affiliated with DePaul University.")

origins = [o.strip() for o in os.environ.get("ALLOWED_ORIGINS", "http://localhost:5173").split(",") if o.strip()]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["*"], allow_headers=["*"])


# ---------- schemas -----------------------------------------------------------------
class AskIn(BaseModel):
    question: str = Field(min_length=2, max_length=500)


class FeedbackIn(BaseModel):
    helpful: bool


class EscalationPatch(BaseModel):
    resolved: bool
    staff_note: str | None = Field(default=None, max_length=1000)


def serialize(r: Result, log_id: int) -> dict:
    return {
        "id": log_id,
        "status": r.status,
        "text": r.text,
        "question": r.question,
        "citations": [c.__dict__ for c in r.citations],
        "referrals": [o.to_dict() for o in r.referrals],
        "handoff": r.handoff_office.to_dict() if r.handoff_office else None,
        "handoff_reason": r.handoff_reason,
        "pii_redacted": r.pii_redacted,
        "mode": r.mode,
    }


def require_desk() -> AidDesk:
    if state["desk"] is None:
        raise HTTPException(503, state["error"] or "Index not loaded")
    return state["desk"]


def rate_limited(bucket: str):
    """Dependency: 429 with a friendly message once a visitor goes over the per-minute limit."""
    def check(request: Request) -> None:
        wait = limiter.check(client_ip(request, settings.trusted_proxy_hops), bucket)
        if wait is not None:
            raise HTTPException(429, RATE_LIMIT_MESSAGE, headers=retry_after_header(wait))
    return check


def require_admin(x_admin_password: str | None = Header(default=None)) -> None:
    if settings.admin_password and x_admin_password != settings.admin_password:
        raise HTTPException(401, "Wrong or missing staff password")


# ---------- routes --------------------------------------------------------------------
@app.get("/api/health")
def health(request: Request):
    desk = state["desk"]
    meta = getattr(desk.retriever, "meta", {}) if desk else {}
    llm_error = state["llm_error"]
    return {
        # not ok if the configured LLM model is unusable: the chat page shows this as a warning
        "ok": desk is not None and not llm_error,
        "error": state["error"] or llm_error,
        "llm_error": llm_error,
        "mode": desk.current_mode if desk else None,  # "extractive (daily cap)" once the cap is hit
        "llm_daily_cap": desk.llm_cap.status() if desk and desk.llm is not None else None,
        "index": {k: meta.get(k) for k in ("pages", "chunks", "built_at", "embedder")},
        "admin_protected": bool(settings.admin_password),
        "version": __version__,
        # The caller's own request only: the IP the rate limit counts them under, and how many
        # X-Forwarded-For entries arrived. Used once after deploying to check
        # AIDDESK_TRUSTED_PROXY_HOPS against what the host's proxy really sends.
        "client": {
            "rate_limit_ip": client_ip(request, settings.trusted_proxy_hops),
            "forwarded_for_entries": len([e for e in request.headers.get("x-forwarded-for", "").split(",")
                                          if e.strip()]),
            "trusted_proxy_hops": settings.trusted_proxy_hops,
        },
    }


@app.get("/api/common-questions")
def common_questions():
    return COMMON_QUESTIONS


@app.post("/api/ask", dependencies=[Depends(rate_limited("ask"))])
def ask(body: AskIn, desk: AidDesk = Depends(require_desk)):
    result = desk.ask(body.question)
    log_id = state["log"].record(result)
    return serialize(result, log_id)


@app.post("/api/feedback/{log_id}", dependencies=[Depends(rate_limited("feedback"))])
def feedback(log_id: int, body: FeedbackIn):
    state["log"].feedback(log_id, body.helpful)
    return {"ok": True, "escalated": not body.helpful}


@app.get("/api/admin/check", dependencies=[Depends(require_admin)])
def admin_check():
    return {"ok": True}


@app.get("/api/admin/interactions", dependencies=[Depends(require_admin)])
def interactions():
    rows = state["log"].rows()
    needs = [r for r in rows if r["status"] == "handoff" or r["feedback"] == 0 or r["reason"] == "account_specific"]
    total = len(rows)
    answered = sum(r["status"] == "answered" for r in rows)
    return {
        "stats": {
            "total": total,
            "answered": answered,
            "answered_rate": round(answered / total, 3) if total else 0,
            "sent_to_staff": len(needs),
            "open": sum(not r["resolved"] for r in needs),
            "referred": sum(r["status"] == "referred" for r in rows),
        },
        "rows": rows,
    }


@app.patch("/api/admin/interactions/{log_id}", dependencies=[Depends(require_admin)])
def update_interaction(log_id: int, body: EscalationPatch):
    state["log"].update(log_id, body.resolved, body.staff_note or None)
    return {"ok": True}
