"""Reglas del token simple de desarrollo (sin JWT)."""

from __future__ import annotations

import pytest

from app.core.config import Settings
from app.core.security import matches_dev_login

JWT_SECRET = "test-secret-with-enough-length-0001"


def _settings(**overrides: object) -> Settings:
    base: dict[str, object] = {
        "jwt_secret": JWT_SECRET,
        "database_url": "sqlite+aiosqlite:///./unused.db",
        "env": "local",
        "dev_access_token": "1234",
    }
    base.update(overrides)
    return Settings(**base)  # type: ignore[arg-type]


@pytest.mark.parametrize("env", ["local", "dev", "LOCAL", " dev "])
def test_accepts_dev_token_in_dev_environments(env: str) -> None:
    assert matches_dev_login("1234", _settings(env=env)) is True


@pytest.mark.parametrize("env", ["production", "staging", "test"])
def test_ignores_dev_token_outside_dev_environments(env: str) -> None:
    assert matches_dev_login("1234", _settings(env=env)) is False


def test_rejects_other_tokens() -> None:
    assert matches_dev_login("12345", _settings()) is False
    assert matches_dev_login("", _settings()) is False


def test_disabled_when_not_configured() -> None:
    assert matches_dev_login("1234", _settings(dev_access_token=None)) is False
