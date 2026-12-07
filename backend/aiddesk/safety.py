"""Privacy guards: AidDesk never needs personal data, so it removes it before the
question reaches the LLM or the escalation log, and flags account-specific questions
that only staff (who can see records) can answer."""
from __future__ import annotations

import re

_PII = [
    (re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "[SSN]"),
    (re.compile(r"\b\d{9}\b"), "[NUMBER]"),
    (re.compile(r"\b\d{7}\b"), "[STUDENT-ID]"),                       # DePaul IDs are 7 digits
    (re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b"), "[EMAIL]"),
    (re.compile(r"\(?\b\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b"), "[PHONE]"),
    (re.compile(r"\b(?:\d[ -]?){13,19}\b"), "[CARD]"),
]

# "How do I add DePaul to my FAFSA?" is general. "Why was my grant reduced?" needs records.
# Account-specific = the student's own record + a status or problem word.
_OWN_RECORD = re.compile(
    r"\b(my|our)\s+(\w+\s+)?(aid|award|offer|package|refund|account|balance|loan|grant|scholarship|"
    r"disbursement|verification|fafsa|sai|hold|bill|pell|status|file)\b",
    re.I,
)
_STATUS_OR_PROBLEM = re.compile(
    r"\b(why|status|cancel+ed|reduced|lower|missing|wrong|error|stuck|pending|selected|"
    r"(not|never) (received|showing|shown|paid|arrived|processed)|hasn'?t|haven'?t|didn'?t|"
    r"when will|still (waiting|not)|where is)\b",
    re.I,
)


def redact(text: str) -> tuple[str, bool]:
    """Return (redacted_text, found_pii)."""
    out, found = text, False
    for rx, token in _PII:
        out, n = rx.subn(token, out)
        found = found or n > 0
    return out, found


def is_account_specific(text: str) -> bool:
    return bool(_OWN_RECORD.search(text) and _STATUS_OR_PROBLEM.search(text))
