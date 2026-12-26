"""Contratos Pydantic de usuarios (T-008, T-010)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from app.db.models import User
from app.schemas.user import (
    AdminPasswordResetRequest,
    UserCreateRequest,
    UserRead,
    UserUpdateRequest,
    to_user_read,
)


def _user(**overrides: object) -> User:
    now = datetime.now(UTC).replace(tzinfo=None)
    base: dict[str, object] = {
        "id": uuid.uuid4(),
        "username": "operador",
        "display_name": "Operador Uno",
        "role": "operador",
        "password_hash": "$argon2id$hash",
        "must_change_password": False,
        "is_active": True,
        "failed_attempts": 0,
        "locked_until": None,
        "created_at": now,
        "updated_at": now,
    }
    base.update(overrides)
    return User(**base)


def test_create_request_trims_and_forbids_extra_fields() -> None:
    request = UserCreateRequest(
        username="  NuevoUser  ",
        display_name="  Nuevo Usuario  ",
        role="supervisor",
        initial_password="Password123!",
    )
    assert request.username == "NuevoUser"
    assert request.display_name == "Nuevo Usuario"

    with pytest.raises(ValidationError):
        UserCreateRequest(
            username="valido",
            display_name="Valido",
            role="root",
            initial_password="Password123!",
        )
    with pytest.raises(ValidationError):
        UserCreateRequest(
            username="valido",
            display_name="Valido",
            role="operador",
            initial_password="Password123!",
            extra="no",
        )
    with pytest.raises(ValidationError):
        UserCreateRequest(
            username="   ",
            display_name="Valido",
            role="operador",
            initial_password="Password123!",
        )


def test_update_request_requires_at_least_one_field() -> None:
    with pytest.raises(ValidationError):
        UserUpdateRequest()
    with pytest.raises(ValidationError):
        UserUpdateRequest(display_name=None, role=None)
    assert UserUpdateRequest(role="admin").role == "admin"
    assert UserUpdateRequest(display_name="  Nuevo  ").display_name == "Nuevo"


def test_reset_request_keeps_short_value_for_service_policy_error() -> None:
    request = AdminPasswordResetRequest(temporary_password="Corta1!")
    assert request.temporary_password == "Corta1!"


def test_to_user_read_locked_and_utc_normalization() -> None:
    now = datetime.now(UTC)
    locked_until = now + timedelta(minutes=5)
    user = _user(
        id=uuid.uuid4(),
        locked_until=locked_until,
        must_change_password=True,
        created_at=datetime.now(UTC).replace(tzinfo=None),
        updated_at=datetime.now(UTC).replace(tzinfo=None),
    )
    read = to_user_read(user, now=now)
    assert isinstance(read, UserRead)
    assert read.is_locked is True
    assert read.locked_until == locked_until
    assert read.must_change_password is True
    assert read.created_at.tzinfo == UTC
    assert read.updated_at.tzinfo == UTC
    dumped = read.model_dump()
    assert "password_hash" not in dumped
    assert "must_change_password" in dumped

    expired = to_user_read(_user(locked_until=now - timedelta(minutes=1)), now=now)
    assert expired.is_locked is False
    assert expired.locked_until is None

    unlocked = to_user_read(_user(locked_until=None), now=now)
    assert unlocked.is_locked is False
    assert unlocked.locked_until is None
