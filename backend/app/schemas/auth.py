"""Contratos Pydantic de autenticacion y sesiones (SPEC-006, openapi v2.0.0)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints

from app.db.models import User
from app.schemas.common import UtcDatetime

UserRole = Literal["operador", "supervisor", "repartidor", "admin"]

Username64 = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)
]
Password128 = Annotated[str, StringConstraints(min_length=1, max_length=128)]
# La longitud se valida en el servicio para devolver `password_policy_violation`.
NewPassword = Annotated[str, StringConstraints(min_length=1, max_length=1024)]


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: Username64
    password: Password128


class RefreshTokenRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    refresh_token: Annotated[str, StringConstraints(min_length=1, max_length=512)]


class ChangePasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    current_password: Password128
    new_password: NewPassword


class AuthenticatedUser(BaseModel):
    id: uuid.UUID
    username: str
    display_name: str
    role: UserRole
    must_change_password: bool


class WebSessionResponse(BaseModel):
    user: AuthenticatedUser
    access_token_expires_at: UtcDatetime
    absolute_expires_at: UtcDatetime
    csrf_token: str


class TokenPairResponse(BaseModel):
    access_token: str
    access_token_expires_at: UtcDatetime
    refresh_token: str
    refresh_token_expires_at: UtcDatetime
    absolute_expires_at: UtcDatetime
    user: AuthenticatedUser


def to_authenticated_user(user: User) -> AuthenticatedUser:
    return AuthenticatedUser(
        id=user.id,
        username=user.username,
        display_name=user.display_name,
        role=user.role,  # type: ignore[arg-type]
        must_change_password=user.must_change_password,
    )


def to_web_session_response(
    *,
    user: User,
    access_token_expires_at: datetime,
    absolute_expires_at: datetime,
    csrf_token: str,
) -> WebSessionResponse:
    return WebSessionResponse(
        user=to_authenticated_user(user),
        access_token_expires_at=access_token_expires_at,
        absolute_expires_at=absolute_expires_at,
        csrf_token=csrf_token,
    )


def to_token_pair_response(
    *,
    user: User,
    access_token: str,
    access_token_expires_at: datetime,
    refresh_token: str,
    refresh_token_expires_at: datetime,
    absolute_expires_at: datetime,
) -> TokenPairResponse:
    return TokenPairResponse(
        access_token=access_token,
        access_token_expires_at=access_token_expires_at,
        refresh_token=refresh_token,
        refresh_token_expires_at=refresh_token_expires_at,
        absolute_expires_at=absolute_expires_at,
        user=to_authenticated_user(user),
    )
