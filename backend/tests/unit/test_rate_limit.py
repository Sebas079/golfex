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


def test_empty_or_blank_keys_are_normalized_to_one_bucket() -> None:
    limiter = LoginRateLimiter(limit=5, clock=FakeClock())

    assert limiter.try_acquire("") is True
    assert limiter.try_acquire("   ") is True
    assert limiter.tracked_keys == 1
    assert "unknown" in limiter._attempts


def test_max_keys_bounds_memory_and_evicts_oldest_key() -> None:
    clock = FakeClock()
    limiter = LoginRateLimiter(limit=30, max_keys=3, clock=clock)

    for key in ("a", "b", "c"):
        assert limiter.try_acquire(key) is True
    assert limiter.tracked_keys == 3

    assert limiter.try_acquire("d") is True
    assert limiter.tracked_keys == 3
    assert "a" not in limiter._attempts
    assert list(limiter._attempts) == ["b", "c", "d"]


def test_expired_keys_are_purged_without_waiting_for_capacity() -> None:
    clock = FakeClock()
    limiter = LoginRateLimiter(limit=30, window_seconds=60.0, max_keys=100, clock=clock)

    assert limiter.try_acquire("old") is True
    clock.now += 61
    assert limiter.try_acquire("new") is True

    assert limiter.tracked_keys == 1
    assert "old" not in limiter._attempts
    assert "new" in limiter._attempts


def test_rejected_key_stays_bounded_and_other_keys_unaffected() -> None:
    clock = FakeClock()
    limiter = LoginRateLimiter(limit=2, window_seconds=60.0, max_keys=10, clock=clock)

    assert limiter.try_acquire("ip-a") is True
    assert limiter.try_acquire("ip-a") is True
    assert limiter.try_acquire("ip-a") is False
    assert limiter.tracked_keys == 1
    assert "ip-b" not in limiter._attempts
    assert limiter.try_acquire("ip-b") is True
    assert limiter.tracked_keys == 2
