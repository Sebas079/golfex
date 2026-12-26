"""Contratos Pydantic de gestion de usuarios (SPEC-006, openapi v2.0.0)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Literal, cast

from pydantic import BaseModel, ConfigDict, StringConstraints, model_validator

from app.db.models import User, utcnow
from app.schemas.common import Page, UtcDatetime, ensure_utc

UserRole = Literal["operador", "supervisor", "repartidor", "admin"]

Username64 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]
DisplayName200 = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
]
# La longitud se valida en el servicio para devolver `password_policy_violation`.
PasswordInput = Annotated[str, StringConstraints(min_length=1, max_length=1024)]


class UserCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: Username64
    display_name: DisplayName200
    role: UserRole
    initial_password: PasswordInput


class UserUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: DisplayName200 | None = None
    role: UserRole | None = None

    @model_validator(mode="after")
    def require_at_least_one_field(self) -> UserUpdateRequest:
        if self.display_name is None and self.role is None:
            raise ValueError("Debe indicar al menos uno de: display_name, role.")
        return self


class AdminPasswordResetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    temporary_password: PasswordInput


class UserRead(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: uuid.UUID
    username: str
    display_name: str
    role: UserRole
    is_active: bool
    must_change_password: bool
    is_locked: bool
    locked_until: UtcDatetime | None
    created_at: UtcDatetime
    updated_at: UtcDatetime


class UserPage(Page[UserRead]):
    pass


def to_user_read(user: User, *, now: datetime | None = None) -> UserRead:
    """Serializa un usuario sin exponer hash, tokens ni sesiones (RF-039)."""
    reference = ensure_utc(now) if now is not None else utcnow()
    locked_until = ensure_utc(user.locked_until) if user.locked_until is not None else None
    is_locked = locked_until is not None and locked_until > reference
    return UserRead(
        id=user.id,
        username=user.username,
        display_name=user.display_name,
        role=cast(UserRole, user.role),
        is_active=user.is_active,
        must_change_password=user.must_change_password,
        is_locked=is_locked,
        locked_until=locked_until if is_locked else None,
        created_at=user.created_at,
        updated_at=user.updated_at,
    )
