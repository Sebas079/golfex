"""Resolucion segura de IP de cliente detras de proxy (SPEC-006 T-014/T-026)."""

from __future__ import annotations

import pytest
from starlette.requests import Request

from app.api.deps import resolve_client_ip
from app.core.config import Settings

JWT_SECRET = "test-secret-with-enough-length-0001"


def _settings(trusted_proxies: str = "") -> Settings:
    return Settings(
        jwt_secret=JWT_SECRET,
        env="test",
        trusted_proxies=trusted_proxies,
    )


def _request(peer: str, forwarded: str | None = None) -> Request:
    headers: list[tuple[bytes, bytes]] = []
    if forwarded is not None:
        headers.append((b"x-forwarded-for", forwarded.encode("utf-8")))
    return Request(
        {
            "type": "http",
            "method": "POST",
            "path": "/api/v1/auth/web/login",
            "headers": headers,
            "client": (peer, 1234),
            "server": ("test", 443),
            "scheme": "https",
            "query_string": b"",
            "root_path": "",
        }
    )


def test_without_trusted_proxies_ignores_forwarded_for() -> None:
    request = _request("203.0.113.10", "198.51.100.7")

    assert resolve_client_ip(request, _settings()) == "203.0.113.10"


def test_forwarded_for_ignored_when_peer_is_not_trusted() -> None:
    request = _request("203.0.113.10", "198.51.100.7")

    assert resolve_client_ip(request, _settings("10.0.0.1/32")) == "203.0.113.10"


def test_trusted_peer_uses_rightmost_untrusted_forwarded_address() -> None:
    request = _request("10.0.0.5", "198.51.100.7, 203.0.113.44, 10.0.0.2")

    result = resolve_client_ip(request, _settings("10.0.0.0/24, 10.0.0.5/32"))

    assert result == "203.0.113.44"


def test_malformed_forwarded_for_falls_back_to_trusted_peer() -> None:
    request = _request("10.0.0.5", "203.0.113.44, no-es-una-ip")

    result = resolve_client_ip(request, _settings("10.0.0.5/32"))

    assert result == "10.0.0.5"


def test_all_trusted_chain_falls_back_to_peer() -> None:
    request = _request("10.0.0.5", "10.0.0.2")

    result = resolve_client_ip(request, _settings("10.0.0.0/24"))

    assert result == "10.0.0.5"


def test_missing_client_and_forwarded_header() -> None:
    request = Request(
        {
            "type": "http",
            "method": "POST",
            "path": "/",
            "headers": [],
            "client": None,
            "server": ("test", 443),
            "scheme": "https",
            "query_string": b"",
            "root_path": "",
        }
    )

    assert resolve_client_ip(request, _settings()) == "unknown"


@pytest.mark.parametrize(
    "value",
    ["10.0.0.0/24, 192.168.1.10", "2001:db8::/32", "127.0.0.1"],
)
def test_valid_trusted_proxies_are_accepted(value: str) -> None:
    settings = _settings(value)

    assert len(settings.parsed_trusted_proxies()) >= 1


@pytest.mark.parametrize("value", ["no-es-ip", "10.0.0.1/99", "*"])
def test_invalid_trusted_proxies_are_rejected(value: str) -> None:
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        _settings(value)
