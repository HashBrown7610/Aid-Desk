from starlette.requests import Request

from aiddesk.ratelimit import RateLimiter, client_ip


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def test_window_slides_and_reports_wait():
    clock = Clock()
    rl = RateLimiter(2, window_s=60, clock=clock)
    assert rl.check("a") is None
    clock.t += 30
    assert rl.check("a") is None
    assert rl.check("a") == 30  # oldest request leaves the window in 30 s
    assert rl.check("b") is None  # other visitors have their own window
    clock.t += 30
    assert rl.check("a") is None


def test_zero_disables_the_limit():
    rl = RateLimiter(0)
    assert all(rl.check("a") is None for _ in range(100))


def _request(headers=None, host="10.0.0.1"):
    raw = [(k.lower().encode(), v.encode()) for k, v in (headers or {}).items()]
    return Request({"type": "http", "headers": raw, "client": (host, 1234)})


def test_client_ip_uses_the_entry_added_by_the_trusted_proxy():
    spoofed = _request({"X-Forwarded-For": "6.6.6.6, 203.0.113.7"})
    assert client_ip(spoofed) == "203.0.113.7"  # 1 hop: last entry, the client's guess is ignored
    two_proxies = _request({"X-Forwarded-For": "6.6.6.6, 203.0.113.7, 172.16.0.5"})
    assert client_ip(two_proxies, trusted_hops=2) == "203.0.113.7"


def test_client_ip_falls_back_to_the_socket_address():
    assert client_ip(_request()) == "10.0.0.1"  # no proxy header (local dev)
    assert client_ip(_request({"X-Forwarded-For": "203.0.113.7"}), trusted_hops=2) == "10.0.0.1"  # too few hops
    assert client_ip(_request({"X-Forwarded-For": "203.0.113.7"}), trusted_hops=0) == "10.0.0.1"  # header ignored
