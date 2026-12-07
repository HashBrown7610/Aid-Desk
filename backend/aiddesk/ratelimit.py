"""Per-visitor rate limit for the public endpoints (/api/ask, /api/feedback).

In memory, one sliding 60 s window per (IP, bucket). That is enough for a single free
instance with one worker; it resets on restart and isn't shared between workers.

Behind Render's proxy every request comes from the proxy, so the visitor's IP is read from
X-Forwarded-For. Each proxy appends the address it received the request from, so with N
trusted proxy hops the visitor is the N-th entry from the RIGHT; anything further left was
sent by the client and can be faked. Too few entries (a request that skipped the proxy)
falls back to the socket address. hops=0 ignores the header.
"""
from __future__ import annotations

import math
import threading
import time
from collections import deque

from fastapi import Request

WINDOW_S = 60.0
MESSAGE = "You're sending messages too quickly. Please wait a minute and try again."


def client_ip(request: Request, trusted_hops: int = 1) -> str:
    peer = request.client.host if request.client else "unknown"
    if trusted_hops <= 0:
        return peer
    entries = [e.strip() for e in request.headers.get("x-forwarded-for", "").split(",") if e.strip()]
    if len(entries) < trusted_hops:
        return peer
    return entries[-trusted_hops]


class RateLimiter:
    def __init__(self, per_minute: int, window_s: float = WINDOW_S, clock=time.monotonic):
        self.per_minute, self.window_s, self.clock = per_minute, window_s, clock
        self._hits: dict[tuple[str, str], deque[float]] = {}
        self._lock = threading.Lock()  # sync endpoints run in a thread pool

    def check(self, key: str, bucket: str = "default") -> float | None:
        """Record a request. Returns None if allowed, else seconds until the next one is."""
        if self.per_minute <= 0:  # 0 disables the limit
            return None
        now = self.clock()
        with self._lock:
            if len(self._hits) > 10_000:  # drop idle visitors so memory stays small
                self._hits = {k: q for k, q in self._hits.items() if q and now - q[-1] < self.window_s}
            q = self._hits.setdefault((key, bucket), deque())
            while q and now - q[0] >= self.window_s:
                q.popleft()
            if len(q) >= self.per_minute:
                return max(self.window_s - (now - q[0]), 0.0)
            q.append(now)
            return None


def retry_after_header(seconds: float) -> dict[str, str]:
    return {"Retry-After": str(max(1, math.ceil(seconds)))}
