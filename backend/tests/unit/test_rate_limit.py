"""Ventana deslizante del límite de login (SPEC-006 T-014)."""

from __future__ import annotations

from app.core.rate_limit import LoginRateLimiter


class FakeClock:
    def __init__(self, start: float = 1000.0) -> None:
        self.now = start

    def __call__(self) -> float:
        return self.now


def test_allows_thirty_attempts_and_rejects_the_31st_per_key() -> None:
    clock = FakeClock()
    limiter = LoginRateLimiter(clock=clock)

    assert all(limiter.try_acquire("203.0.113.10") for _ in range(30))
    assert limiter.try_acquire("203.0.113.10") is False
    assert limiter.try_acquire("203.0.113.20") is True


def test_window_slides_and_frees_expired_attempts() -> None:
    clock = FakeClock()
    limiter = LoginRateLimiter(limit=2, window_seconds=60.0, clock=clock)

    assert limiter.try_acquire("ip") is True
    clock.now += 1
    assert limiter.try_acquire("ip") is True
    assert limiter.try_acquire("ip") is False

    clock.now += 59  # t=1060: expira el intento de t=1000
    assert limiter.try_acquire("ip") is True
    assert limiter.try_acquire("ip") is False

    clock.now += 1  # t=1061: expira el intento de t=1001
    assert limiter.try_acquire("ip") is True
    assert limiter.try_acquire("ip") is False


def test_reset_clears_state() -> None:
    limiter = LoginRateLimiter(limit=1, clock=FakeClock())

    assert limiter.try_acquire("ip") is True
    assert limiter.try_acquire("ip") is False
    limiter.reset()
    assert limiter.try_acquire("ip") is True
