"""Unitarios de primitivas de seguridad (SPEC-006 RF-002..RF-004, RF-017..RF-020)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.core.errors import Unauthorized
from app.core.security import (
    create_access_token,
    csrf_matches,
    decode_access_token,
    generate_csrf_token,
    generate_refresh_token,
    hash_opaque_token,
    hash_password,
    normalize_username,
    password_meets_policy,
    verify_dummy_password,
    verify_password,
)
from app.db.models import User

JWT_SECRET = "test-secret-with-enough-length-0001"


def _settings(**overrides: object) -> Settings:
    base: dict[str, object] = {"jwt_secret": JWT_SECRET, "env": "test"}
    base.update(overrides)
    return Settings(**base)  # type: ignore[arg-type]


def _user(username: str = "operador", role: str = "operador") -> User:
    return User(
        id=uuid.uuid4(),
        username=username,
        display_name="Operador Deposito",
        role=role,
        password_hash="!",
    )


def test_password_hash_is_argon2id_and_verifies() -> None:
    encoded = hash_password("Password123!")

    assert encoded.startswith("$argon2id$")
    assert "Password123!" not in encoded
    assert verify_password("Password123!", encoded) is True
    assert verify_password("Password123?", encoded) is False
    assert verify_password("Password123!", "no-es-un-hash") is False
    verify_dummy_password("cualquiera")  # no debe lanzar


def test_normalize_username_trims_and_lowercases() -> None:
    assert normalize_username("  Operador.Uno  ") == "operador.uno"


@pytest.mark.parametrize(
    "password",
    ["ClaveSegura123!", "OtraClave#2026", "Abcdefghij1!"],
)
def test_password_policy_accepts_valid_passwords(password: str) -> None:
    assert password_meets_policy(password, username="operador", display_name="Operador") is True


@pytest.mark.parametrize(
    "password",
    [
        "Corta1!",  # menos de 12
        "a" * 126 + "A1!",  # mas de 128
        "sinmayusculas1!",  # sin mayuscula
        "SINMINUSCULAS1!",  # sin minuscula
        "SinDigitos!!!!",  # sin digito
        "SinEspecial1234",  # sin especial
        "ConEspacio 123",  # espacio no cuenta como especial
    ],
)
def test_password_policy_rejects_weak_passwords(password: str) -> None:
    assert password_meets_policy(password, username="operador", display_name="Operador") is False


def test_password_policy_rejects_username_or_display_name() -> None:
    assert (
        password_meets_policy("Password123!", username=" password123! ", display_name="Operador")
        is False
    )
    assert (
        password_meets_policy("NombreClave1!", username="operador", display_name="nombreclave1!")
        is False
    )


def test_opaque_tokens_are_random_and_only_hash_is_stored() -> None:
    first = generate_refresh_token()
    second = generate_refresh_token()
    csrf = generate_csrf_token()

    assert first != second
    assert len(first) >= 32
    assert len(csrf) >= 32
    digest = hash_opaque_token(first)
    assert len(digest) == 32
    assert digest == hash_opaque_token(first)
    assert digest != first.encode()
    assert csrf_matches(csrf, hash_opaque_token(csrf)) is True
    assert csrf_matches(None, hash_opaque_token(csrf)) is False
    assert csrf_matches("otro", hash_opaque_token(csrf)) is False
    assert csrf_matches(csrf, None) is False


def test_access_token_roundtrip_and_claims() -> None:
    settings = _settings()
    user = _user(username=" OperadorUno ")
    session_id = uuid.uuid4()
    expires_at = datetime.now(UTC) + timedelta(minutes=15)

    token = create_access_token(
        user=user, session_id=session_id, expires_at=expires_at, settings=settings
    )
    claims = decode_access_token(token, settings)

    assert claims.sub == "operadoruno"
    assert claims.sid == str(session_id)
    assert claims.role == "operador"


def test_access_token_rejects_tampered_expired_and_missing_sid() -> None:
    import jwt

    settings = _settings()
    user = _user()
    session_id = uuid.uuid4()
    now = datetime.now(UTC)

    expired = create_access_token(
        user=user,
        session_id=session_id,
        expires_at=now - timedelta(seconds=1),
        settings=settings,
    )
    with pytest.raises(Unauthorized):
        decode_access_token(expired, settings)

    wrong_secret = create_access_token(
        user=user,
        session_id=session_id,
        expires_at=now + timedelta(minutes=5),
        settings=_settings(jwt_secret="otro-secreto-suficientemente-largo"),
    )
    with pytest.raises(Unauthorized):
        decode_access_token(wrong_secret, settings)

    no_sid = jwt.encode(
        {"sub": "operador", "exp": now + timedelta(minutes=5)},
        JWT_SECRET,
        algorithm="HS256",
    )
    with pytest.raises(Unauthorized):
        decode_access_token(no_sid, settings)

    garbage = jwt.encode(
        {"sub": " ", "sid": str(session_id), "exp": now + timedelta(minutes=5)},
        JWT_SECRET,
        algorithm="HS256",
    )
    with pytest.raises(Unauthorized):
        decode_access_token(garbage, settings)


def test_access_ttl_cannot_exceed_fifteen_minutes() -> None:
    with pytest.raises(ValidationError):
        _settings(access_token_ttl_seconds=901)
    assert _settings(access_token_ttl_seconds=900).access_token_ttl_seconds == 900


def test_jwt_secret_requires_at_least_32_bytes() -> None:
    with pytest.raises(ValidationError):
        _settings(jwt_secret="x" * 16)
    with pytest.raises(ValidationError):
        _settings(jwt_secret="x" * 31)
    assert _settings(jwt_secret="x" * 32).jwt_secret == "x" * 32


@pytest.mark.parametrize("algorithm", ["HS256", "HS384", "HS512"])
def test_jwt_algorithm_accepts_hmac_allowlist(algorithm: str) -> None:
    assert _settings(jwt_algorithm=algorithm).jwt_algorithm == algorithm


@pytest.mark.parametrize("algorithm", ["none", "HS123", "RS256", "ES256", ""])
def test_jwt_algorithm_rejects_values_outside_allowlist(algorithm: str) -> None:
    with pytest.raises(ValidationError):
        _settings(jwt_algorithm=algorithm)
