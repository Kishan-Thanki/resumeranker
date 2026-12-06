from __future__ import annotations

import pytest

from console.security.limits import RateLimiter


def test_first_request_allowed() -> None:
    limiter = RateLimiter()
    assert limiter.check("client-a") == (True, 0.0, False)


def test_different_clients_independent(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RATE_LIMIT_MAX_REQUESTS", "1")
    limiter = RateLimiter()

    assert limiter.check("client-a")[0] is True
    assert limiter.check("client-b")[0] is True


def test_burst_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RATE_LIMIT_MAX_REQUESTS", "1")
    limiter = RateLimiter()

    assert limiter.check("client-a")[0] is True

    allowed, retry_after, human_check = limiter.check("client-a")

    assert allowed is False
    assert retry_after > 0
    assert human_check is False


def test_daily_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DAILY_REQUEST_LIMIT", "1")
    limiter = RateLimiter()

    assert limiter.check("client-a")[0] is True
    assert limiter.check("client-a")[0] is False


def test_human_check_threshold(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RATE_LIMIT_MAX_REQUESTS", "1")
    monkeypatch.setenv("HUMAN_CHECK_ENABLED", "true")
    monkeypatch.setenv("HUMAN_CHECK_THRESHOLD", "2")

    limiter = RateLimiter()
    limiter.check("client-a")

    assert limiter.check("client-a")[2] is False
    assert limiter.check("client-a")[2] is True


def test_empty_client_key_rejected() -> None:
    limiter = RateLimiter()

    with pytest.raises(ValueError, match="Client key"):
        limiter.check("")
