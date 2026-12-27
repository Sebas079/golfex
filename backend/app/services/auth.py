"""Servicios de autenticacion y sesiones (T-001..T-006, RF-001..RF-028).

Toda la logica de negocio de login, renovacion, logout y cambio de contrasena
vive aqui; los routers solo traducen HTTP y las cookies del portal web.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal

from app.core import security
from app.core.config import Settings
from app.core.errors import (
    CsrfInvalid,
    CurrentPasswordInvalid,
    InvalidCredentials,
    InvalidRefreshToken,
    PasswordPolicyViolation,
    Unauthorized,
)
from app.db.models import AuthSession, RefreshToken, SecurityEvent, User, utcnow
from app.repositories.sqlalchemy import UnitOfWork
from app.schemas.common import ensure_utc

Channel = Literal["web", "android"]

WEB_SESSION_TTL = timedelta(days=7)
ANDROID_SESSION_TTL = timedelta(days=30)
FAILED_ATTEMPT_THRESHOLD = 5
FAILED_ATTEMPT_WINDOW = timedelta(minutes=15)
LOCK_DURATION = timedelta(minutes=15)


@dataclass(slots=True)
class AuthSessionResult:
    user: User
    session_id: uuid.UUID
    channel: str
    access_token: str
    access_token_expires_at: datetime
    refresh_token: str
    refresh_token_expires_at: datetime
    absolute_expires_at: datetime
    csrf_token: str | None


def _record_event(
    uow: UnitOfWork,
    *,
    user_id: uuid.UUID | None,
    action: str,
    result: str,
    occurred_at: datetime,
) -> None:
    uow.security_events.add(
        SecurityEvent(
            user_id=user_id,
            action=action,
            result=result,
            occurred_at=occurred_at,
        )
    )


async def _commit_event(
    uow: UnitOfWork,
    *,
    user_id: uuid.UUID | None,
    action: str,
    result: str,
    occurred_at: datetime,
) -> None:
    """Registra un evento aislado tras cerrar la transaccion de lectura previa."""
    await uow.rollback()
    _record_event(
        uow, user_id=user_id, action=action, result=result, occurred_at=occurred_at
    )
    await uow.commit()


def _session_ttl(channel: Channel) -> timedelta:
    return WEB_SESSION_TTL if channel == "web" else ANDROID_SESSION_TTL


async def _issue_session(
    uow: UnitOfWork,
    settings: Settings,
    user: User,
    channel: Channel,
    now: datetime,
) -> AuthSessionResult:
    session_id = uuid.uuid4()
    absolute_expires_at = now + _session_ttl(channel)
    access_expires_at = min(
        now + timedelta(seconds=settings.access_token_ttl_seconds),
        absolute_expires_at,
    )

    csrf_token: str | None = None
    csrf_hash: bytes | None = None
    if channel == "web":
        csrf_token = security.generate_csrf_token()
        csrf_hash = security.hash_opaque_token(csrf_token)

    auth_session = AuthSession(
        id=session_id,
        user_id=user.id,
        channel=channel,
        csrf_token_hash=csrf_hash,
        created_at=now,
        absolute_expires_at=absolute_expires_at,
        revoked_at=None,
    )
    uow.auth_sessions.add(auth_session)
    await uow.session.flush()

    refresh_secret = security.generate_refresh_token()
    refresh_token = RefreshToken(
        id=uuid.uuid4(),
        session_id=session_id,
        token_hash=security.hash_opaque_token(refresh_secret),
        issued_at=now,
        expires_at=absolute_expires_at,
        used_at=None,
        revoked_at=None,
        replaced_by_id=None,
    )
    uow.refresh_tokens.add(refresh_token)

    access_token = security.create_access_token(
        user=user,
        session_id=session_id,
        expires_at=access_expires_at,
        settings=settings,
    )
    return AuthSessionResult(
        user=user,
        session_id=session_id,
        channel=channel,
        access_token=access_token,
        access_token_expires_at=access_expires_at,
        refresh_token=refresh_secret,
        refresh_token_expires_at=absolute_expires_at,
        absolute_expires_at=absolute_expires_at,
        csrf_token=csrf_token,
    )


async def login(
    uow: UnitOfWork,
    settings: Settings,
    *,
    username: str,
    password: str,
    channel: Channel,
) -> AuthSessionResult:
    """Login web/Android con bloqueo atomico por intentos fallidos."""
    normalized = security.normalize_username(username)
    now = utcnow()

    candidate = await uow.users.get_by_normalized_username(normalized)
    if candidate is None:
        security.verify_dummy_password(password)
        await _commit_event(
            uow,
            user_id=None,
            action="login",
            result="failure",
            occurred_at=now,
        )
        raise InvalidCredentials()

    user_id = candidate.id
    # Cierra la lectura inicial antes de tomar el lock de escritura (SQLite) o
    # row lock (PostgreSQL) que serializa intentos concurrentes (RF-028).
    await uow.rollback()
    user = await uow.users.lock_for_update(user_id)
    if user is None:  # pragma: no cover - la FK/historial impide el borrado
        raise InvalidCredentials()
    now = utcnow()

    lock_expired = (
        user.locked_until is not None and ensure_utc(user.locked_until) <= now
    )
    if lock_expired:
        user.locked_until = None
        user.failed_attempts = 0
        user.failed_attempt_window_started_at = None
        _record_event(
            uow,
            user_id=user.id,
            action="account_unlock",
            result="success",
            occurred_at=now,
        )

    if user.locked_until is not None and ensure_utc(user.locked_until) > now:
        security.verify_dummy_password(password)
        _record_event(
            uow, user_id=user.id, action="login", result="failure", occurred_at=now
        )
        await uow.commit()
        raise InvalidCredentials()

    if not user.is_active:
        security.verify_dummy_password(password)
        _record_event(
            uow, user_id=user.id, action="login", result="failure", occurred_at=now
        )
        await uow.commit()
        raise InvalidCredentials()

    if not security.verify_password(password, user.password_hash):
        window_started = (
            ensure_utc(user.failed_attempt_window_started_at)
            if user.failed_attempt_window_started_at is not None
            else None
        )
        window_expired = (
            window_started is None or window_started <= now - FAILED_ATTEMPT_WINDOW
        )
        if window_expired or user.failed_attempts <= 0:
            user.failed_attempts = 1
            user.failed_attempt_window_started_at = now
        else:
            user.failed_attempts += 1

        if user.failed_attempts >= FAILED_ATTEMPT_THRESHOLD:
            user.locked_until = now + LOCK_DURATION
            _record_event(
                uow,
                user_id=user.id,
                action="account_lock",
                result="success",
                occurred_at=now,
            )
        _record_event(
            uow, user_id=user.id, action="login", result="failure", occurred_at=now
        )
        await uow.commit()
        raise InvalidCredentials()

    # Login exitoso (RF-026): reinicia el contador de intentos.
    user.failed_attempts = 0
    user.failed_attempt_window_started_at = None
    if user.locked_until is not None:
        user.locked_until = None

    result = await _issue_session(uow, settings, user, channel, now)
    _record_event(
        uow, user_id=user.id, action="login", result="success", occurred_at=now
    )
    await uow.commit()
    return result


async def _revoke_session_and_record_reuse(
    uow: UnitOfWork,
    *,
    session_id: uuid.UUID,
    user_id: uuid.UUID | None,
    now: datetime,
) -> None:
    """RF-012: la reutilizacion de un refresh revoca la sesion y sus tokens."""
    await uow.rollback()
    await uow.auth_sessions.revoke(session_id, now)
    await uow.refresh_tokens.revoke_all_for_session(session_id, now)
    _record_event(
        uow,
        user_id=user_id,
        action="session_refresh",
        result="rejected",
        occurred_at=now,
    )
    _record_event(
        uow,
        user_id=user_id,
        action="session_revoke",
        result="success",
        occurred_at=now,
    )
    await uow.commit()


async def refresh_session(
    uow: UnitOfWork,
    settings: Settings,
    *,
    refresh_token: str | None,
    channel: Channel,
    csrf_token: str | None,
) -> AuthSessionResult:
    """Rotacion de refresh token con deteccion de reutilizacion (RF-010..RF-015)."""
    now = utcnow()
    if not refresh_token:
        await _commit_event(
            uow,
            user_id=None,
            action="session_refresh",
            result="rejected",
            occurred_at=now,
        )
        raise InvalidRefreshToken()

    token_hash = security.hash_opaque_token(refresh_token)
    token = await uow.refresh_tokens.get_by_hash(token_hash)
    if token is None:
        await _commit_event(
            uow,
            user_id=None,
            action="session_refresh",
            result="rejected",
            occurred_at=now,
        )
        raise InvalidRefreshToken()

    session = await uow.auth_sessions.get(token.session_id)
    if session is None:  # pragma: no cover - la FK lo impide
        await _commit_event(
            uow,
            user_id=None,
            action="session_refresh",
            result="rejected",
            occurred_at=now,
        )
        raise InvalidRefreshToken()

    user = await uow.users.get(session.user_id)
    token_id = token.id
    token_used_at = token.used_at
    token_revoked_at = token.revoked_at
    token_expires_at = ensure_utc(token.expires_at)
    session_id = session.id
    session_user_id = session.user_id
    session_channel = session.channel
    session_revoked_at = session.revoked_at
    session_absolute_expires_at = ensure_utc(session.absolute_expires_at)
    session_csrf_hash = session.csrf_token_hash
    user_active = user.is_active if user is not None else False

    if session_channel != channel:
        await _commit_event(
            uow,
            user_id=session_user_id,
            action="session_refresh",
            result="rejected",
            occurred_at=now,
        )
        raise InvalidRefreshToken()

    if channel == "web" and not security.csrf_matches(csrf_token, session_csrf_hash):
        await _commit_event(
            uow,
            user_id=session_user_id,
            action="session_refresh",
            result="rejected",
            occurred_at=now,
        )
        raise CsrfInvalid()

    if (
        token_revoked_at is not None
        or token_expires_at <= now
        or session_revoked_at is not None
        or session_absolute_expires_at <= now
        or not user_active
    ):
        await _commit_event(
            uow,
            user_id=session_user_id,
            action="session_refresh",
            result="rejected",
            occurred_at=now,
        )
        raise InvalidRefreshToken()

    if token_used_at is not None:
        await _revoke_session_and_record_reuse(
            uow, session_id=session_id, user_id=session_user_id, now=now
        )
        raise InvalidRefreshToken()

    # Escritura atomica: solo una rotacion puede consumir el token (RF-010/012).
    await uow.rollback()
    now = utcnow()
    consumed = await uow.refresh_tokens.consume(token_id, now)
    if not consumed:
        current_token = await uow.refresh_tokens.get(token_id)
        if current_token is not None and current_token.used_at is not None:
            await _revoke_session_and_record_reuse(
                uow, session_id=session_id, user_id=session_user_id, now=now
            )
        else:
            await _commit_event(
                uow,
                user_id=session_user_id,
                action="session_refresh",
                result="rejected",
                occurred_at=now,
            )
        raise InvalidRefreshToken()

    fresh_session = await uow.auth_sessions.get(session_id)
    fresh_user = (
        await uow.users.get(fresh_session.user_id)
        if fresh_session is not None
        else None
    )
    if (
        fresh_session is None
        or fresh_session.revoked_at is not None
        or ensure_utc(fresh_session.absolute_expires_at) <= now
        or fresh_session.channel != channel
        or fresh_user is None
        or not fresh_user.is_active
    ):
        await _commit_event(
            uow,
            user_id=session_user_id,
            action="session_refresh",
            result="rejected",
            occurred_at=now,
        )
        raise InvalidRefreshToken()

    absolute_expires_at = ensure_utc(fresh_session.absolute_expires_at)
    access_expires_at = min(
        now + timedelta(seconds=settings.access_token_ttl_seconds),
        absolute_expires_at,
    )
    new_refresh_secret = security.generate_refresh_token()
    new_token_id = uuid.uuid4()
    new_refresh = RefreshToken(
        id=new_token_id,
        session_id=session_id,
        token_hash=security.hash_opaque_token(new_refresh_secret),
        issued_at=now,
        expires_at=absolute_expires_at,
        used_at=None,
        revoked_at=None,
        replaced_by_id=token_id,
    )
    uow.refresh_tokens.add(new_refresh)
    await uow.session.flush()
    await uow.refresh_tokens.set_replaced_by(token_id, new_token_id)

    new_csrf_token: str | None = None
    if channel == "web":
        new_csrf_token = security.generate_csrf_token()
        fresh_session.csrf_token_hash = security.hash_opaque_token(new_csrf_token)

    access_token = security.create_access_token(
        user=fresh_user,
        session_id=session_id,
        expires_at=access_expires_at,
        settings=settings,
    )
    _record_event(
        uow,
        user_id=fresh_user.id,
        action="session_refresh",
        result="success",
        occurred_at=now,
    )
    await uow.commit()
    return AuthSessionResult(
        user=fresh_user,
        session_id=session_id,
        channel=channel,
        access_token=access_token,
        access_token_expires_at=access_expires_at,
        refresh_token=new_refresh_secret,
        refresh_token_expires_at=absolute_expires_at,
        absolute_expires_at=absolute_expires_at,
        csrf_token=new_csrf_token,
    )


async def logout_session(
    uow: UnitOfWork,
    *,
    user_id: uuid.UUID,
    session_id: uuid.UUID | None,
) -> None:
    """RF-008/RF-016: revoca la sesion actual y su access/refresh tokens."""
    if session_id is None:
        raise Unauthorized("Se requiere una sesion activa para cerrar sesion.")
    now = utcnow()
    await uow.rollback()
    revoked = await uow.auth_sessions.revoke(session_id, now)
    if not revoked:
        await uow.rollback()
        raise Unauthorized("Se requiere un token de acceso valido.")
    await uow.refresh_tokens.revoke_all_for_session(session_id, now)
    _record_event(
        uow, user_id=user_id, action="logout", result="success", occurred_at=now
    )
    _record_event(
        uow,
        user_id=user_id,
        action="session_revoke",
        result="success",
        occurred_at=now,
    )
    await uow.commit()


async def change_own_password(
    uow: UnitOfWork,
    *,
    user_id: uuid.UUID,
    current_password: str,
    new_password: str,
) -> None:
    """RF-017..RF-021: cambio propio atomico con revocacion de sesiones."""
    await uow.rollback()
    user = await uow.users.lock_for_update(user_id)
    if user is None:  # pragma: no cover - usuario autenticado existente
        raise Unauthorized("Se requiere un token de acceso valido.")
    now = utcnow()

    if not security.verify_password(current_password, user.password_hash):
        _record_event(
            uow,
            user_id=user.id,
            action="password_change",
            result="rejected",
            occurred_at=now,
        )
        await uow.commit()
        raise CurrentPasswordInvalid()

    if not security.password_meets_policy(
        new_password, username=user.username, display_name=user.display_name
    ):
        _record_event(
            uow,
            user_id=user.id,
            action="password_change",
            result="rejected",
            occurred_at=now,
        )
        await uow.commit()
        raise PasswordPolicyViolation()

    user.password_hash = security.hash_password(new_password)
    user.must_change_password = False
    await uow.auth_sessions.revoke_all_for_user(user.id, now)
    await uow.refresh_tokens.revoke_all_for_user(user.id, now)
    _record_event(
        uow,
        user_id=user.id,
        action="password_change",
        result="success",
        occurred_at=now,
    )
    _record_event(
        uow,
        user_id=user.id,
        action="session_revoke",
        result="success",
        occurred_at=now,
    )
    await uow.commit()
