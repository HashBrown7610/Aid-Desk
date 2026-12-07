"""Daily cap on LLM calls, so a busy public demo can't use up the Groq free-tier quota.

Counts calls per UTC day, in memory. A restart starts the count from zero, so after a
mid-day restart the real number of calls that day can go over the cap; it sits below
Groq's 1,000/day so there is room for that.
"""
from __future__ import annotations

import threading
from datetime import datetime, timezone


def utc_today() -> str:
    return datetime.now(timezone.utc).date().isoformat()


class DailyCap:
    def __init__(self, limit: int, today=utc_today):
        self.limit, self.today = limit, today
        self._day, self._used = today(), 0
        self._lock = threading.Lock()

    def _roll(self) -> None:
        day = self.today()
        if day != self._day:  # midnight UTC passed: new allowance
            self._day, self._used = day, 0

    def take(self) -> bool:
        """Use one call if any are left today. limit <= 0 means no cap."""
        with self._lock:
            self._roll()
            if self.limit > 0 and self._used >= self.limit:
                return False
            self._used += 1
            return True

    def status(self) -> dict:
        with self._lock:
            self._roll()
            reached = self.limit > 0 and self._used >= self.limit
            return {"limit": self.limit or None, "used": self._used, "reached": reached,
                    "day": self._day, "resets": "00:00 UTC"}
