"""Utilidades compartidas por los tests de integracion de autenticacion."""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import select

from app.db.models import AuthSession, RefreshToken, SecurityEvent, User

SCAN_PAYLOAD = {
    "id": "QR-AUTH-0001",
    "sender_id": "SENDER-AUTH-1",
    "hash_code": "HASH-AUTH",
    "security_digit": "7",
}


async def db_user(ctx, username: str) -> User:
    async with ctx.factory() as session:
        user = await session.scalar(select(User).where(User.username == username))
        assert user is not None
        return user


async def db_sessions(ctx, user_id: uuid.UUID) -> Sequence[AuthSession]:
    async with ctx.factory() as session:
        rows = await session.scalars(
            select(AuthSession).where(AuthSession.user_id == user_id)
        )
        return rows.all()


async def db_tokens(ctx, session_id: uuid.UUID) -> Sequence[RefreshToken]:
    async with ctx.factory() as session:
        rows = await session.scalars(
            select(RefreshToken)
            .where(RefreshToken.session_id == session_id)
            .order_by(RefreshToken.issued_at, RefreshToken.id)
        )
        return rows.all()


async def db_events(
    ctx, *, user_id: uuid.UUID | None = None, action: str | None = None
) -> Sequence[SecurityEvent]:
    async with ctx.factory() as session:
        stmt = select(SecurityEvent).order_by(
            SecurityEvent.occurred_at, SecurityEvent.id
        )
        if user_id is not None:
            stmt = stmt.where(SecurityEvent.user_id == user_id)
        if action is not None:
            stmt = stmt.where(SecurityEvent.action == action)
        rows = await session.scalars(stmt)
        return rows.all()


async def set_user_fields(ctx, user_id: uuid.UUID, **values: object) -> None:
    async with ctx.factory() as session:
        user = await session.get(User, user_id)
        assert user is not None
        for key, value in values.items():
            setattr(user, key, value)
        await session.commit()


async def set_session_fields(ctx, session_id: uuid.UUID, **values: object) -> None:
    async with ctx.factory() as session:
        auth_session = await session.get(AuthSession, session_id)
        assert auth_session is not None
        for key, value in values.items():
            setattr(auth_session, key, value)
        await session.commit()


async def set_token_fields(ctx, token_id: uuid.UUID, **values: object) -> None:
    async with ctx.factory() as session:
        token = await session.get(RefreshToken, token_id)
        assert token is not None
        for key, value in values.items():
            setattr(token, key, value)
        await session.commit()


def parse_iso(value: str) -> datetime:
    from datetime import UTC

    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=UTC)
