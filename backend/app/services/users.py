"""Gestion de usuarios por `admin` y bootstrap del primer `admin` (T-008..T-010).

Toda la logica de negocio de alta, edicion, activacion/desactivacion,
desbloqueo, restablecimiento de contrasena y eventos de seguridad vive aqui.
Los routers solo traducen HTTP; la CLI de plataforma llama al servicio de
inicializacion fuera de la API publica.
"""

from __future__ import annotations

import hmac
import uuid
from datetime import datetime

from sqlalchemy.exc import IntegrityError

from app.core import security
from app.core.config import Settings
from app.core.errors import (
    FirstAdminAlreadyExists,
    FirstAdminInitRejected,
    InvalidUserData,
    LastAdminProtection,
    PasswordPolicyViolation,
    PlatformAuthorizationRequired,
    SelfAdminRoleRemovalForbidden,
    SelfDeactivationForbidden,
    SelfPasswordResetForbidden,
    UsernameConflict,
    UserNotFound,
)
from app.core.rbac import ROLES
from app.db.models import SecurityEvent, User, utcnow
from app.repositories.sqlalchemy import UnitOfWork
from app.schemas.user import UserPage, UserRead, to_user_read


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


async def _reject(
    uow: UnitOfWork,
    *,
    user_id: uuid.UUID | None,
    action: str,
    occurred_at: datetime,
) -> None:
    """Persiste el evento de rechazo y confirma sin cambios de dominio."""
    _record_event(uow, user_id=user_id, action=action, result="rejected", occurred_at=occurred_at)
    await uow.commit()


async def list_users(
    uow: UnitOfWork,
    *,
    search: str | None,
    role: str | None,
    is_active: bool | None,
    page: int,
    page_size: int,
) -> UserPage:
    """RF-039: listado paginado sin hashes ni tokens."""
    normalized_search = search.strip() if search is not None else None
    if normalized_search == "":
        normalized_search = None
    offset = (page - 1) * page_size
    rows, total = await uow.users.list(
        search=normalized_search,
        role=role,
        is_active=is_active,
        offset=offset,
        limit=page_size,
    )
    now = utcnow()
    return UserPage(
        items=[to_user_read(user, now=now) for user in rows],
        page=page,
        page_size=page_size,
        total=total,
    )


async def create_user(
    uow: UnitOfWork,
    *,
    actor_id: uuid.UUID,
    username: str,
    display_name: str,
    role: str,
    initial_password: str,
) -> UserRead:
    """RF-035..RF-038: alta por `admin`, activa y con username unico normalizado."""
    now = utcnow()
    clean_username = username.strip()
    clean_display_name = display_name.strip()
    if (
        not clean_username
        or len(clean_username) > 64
        or not clean_display_name
        or len(clean_display_name) > 200
        or role not in ROLES
    ):
        await _reject(uow, user_id=actor_id, action="user_create", occurred_at=now)
        raise InvalidUserData()

    normalized = security.normalize_username(clean_username)
    existing = await uow.users.get_by_normalized_username(normalized)
    if existing is not None:
        await _reject(uow, user_id=actor_id, action="user_create", occurred_at=now)
        raise UsernameConflict()

    if not security.password_meets_policy(
        initial_password, username=clean_username, display_name=clean_display_name
    ):
        await _reject(uow, user_id=actor_id, action="user_create", occurred_at=now)
        raise PasswordPolicyViolation()

    user = User(
        username=clean_username,
        display_name=clean_display_name,
        role=role,
        password_hash=security.hash_password(initial_password),
        must_change_password=False,
        is_active=True,
        failed_attempts=0,
        failed_attempt_window_started_at=None,
        locked_until=None,
        created_at=now,
        updated_at=now,
    )
    uow.users.add(user)
    try:
        await uow.session.flush()
    except IntegrityError:
        await uow.rollback()
        await _reject(uow, user_id=actor_id, action="user_create", occurred_at=now)
        raise UsernameConflict() from None

    _record_event(uow, user_id=user.id, action="user_create", result="success", occurred_at=now)
    await uow.commit()
    return to_user_read(user, now=now)


async def update_user(
    uow: UnitOfWork,
    *,
    actor_id: uuid.UUID,
    user_id: uuid.UUID,
    display_name: str | None,
    role: str | None,
) -> UserRead:
    """RF-040, RF-045, RF-046: edita nombre visible y/o rol sin perder admin."""
    await uow.rollback()
    now = utcnow()
    if role is not None and role != "admin":
        # Serializa posibles degradaciones concurrentes de administradores
        # antes de leer el objetivo y contar admins activos (RF-046).
        await uow.users.lock_admin_mutations()
    target = await uow.users.lock_for_update(user_id)
    if target is None:
        await _reject(uow, user_id=actor_id, action="user_update", occurred_at=now)
        raise UserNotFound()

    clean_display_name: str | None = None
    if display_name is not None:
        clean_display_name = display_name.strip()
        if not clean_display_name or len(clean_display_name) > 200:
            await _reject(uow, user_id=target.id, action="user_update", occurred_at=now)
            raise InvalidUserData()
    if role is not None and role not in ROLES:
        await _reject(uow, user_id=target.id, action="user_update", occurred_at=now)
        raise InvalidUserData()

    if target.id == actor_id and role is not None and role != "admin":
        await _reject(uow, user_id=target.id, action="user_update", occurred_at=now)
        raise SelfAdminRoleRemovalForbidden()

    if role is not None and role != "admin" and target.role == "admin" and target.is_active:
        other_active_admins = await uow.users.count_active_admins(exclude_id=target.id)
        if other_active_admins == 0:
            await _reject(uow, user_id=target.id, action="user_update", occurred_at=now)
            raise LastAdminProtection()

    if clean_display_name is not None:
        target.display_name = clean_display_name
    if role is not None:
        target.role = role
    target.updated_at = now
    _record_event(uow, user_id=target.id, action="user_update", result="success", occurred_at=now)
    await uow.commit()
    return to_user_read(target, now=now)


async def deactivate_user(
    uow: UnitOfWork,
    *,
    actor_id: uuid.UUID,
    user_id: uuid.UUID,
) -> UserRead:
    """RF-041, RF-043, RF-044, RF-046: desactiva sin borrar y revoca sesiones."""
    await uow.rollback()
    now = utcnow()
    # Desactivar puede afectar a un admin: serializa contra degradaciones o
    # desactivaciones concurrentes para proteger el último admin (RF-046).
    await uow.users.lock_admin_mutations()
    target = await uow.users.lock_for_update(user_id)
    if target is None:
        await _reject(uow, user_id=actor_id, action="user_deactivate", occurred_at=now)
        raise UserNotFound()

    if target.id == actor_id:
        await _reject(uow, user_id=target.id, action="user_deactivate", occurred_at=now)
        raise SelfDeactivationForbidden()

    if target.is_active and target.role == "admin":
        other_active_admins = await uow.users.count_active_admins(exclude_id=target.id)
        if other_active_admins == 0:
            await _reject(uow, user_id=target.id, action="user_deactivate", occurred_at=now)
            raise LastAdminProtection()

    target.is_active = False
    target.updated_at = now
    revoked_sessions = await uow.auth_sessions.revoke_all_for_user(target.id, now)
    await uow.refresh_tokens.revoke_all_for_user(target.id, now)
    _record_event(
        uow,
        user_id=target.id,
        action="user_deactivate",
        result="success",
        occurred_at=now,
    )
    if revoked_sessions > 0:
        _record_event(
            uow,
            user_id=target.id,
            action="session_revoke",
            result="success",
            occurred_at=now,
        )
    await uow.commit()
    return to_user_read(target, now=now)


async def activate_user(
    uow: UnitOfWork,
    *,
    actor_id: uuid.UUID,
    user_id: uuid.UUID,
) -> UserRead:
    """RF-042: reactiva la cuenta sin restaurar sesiones revocadas."""
    await uow.rollback()
    now = utcnow()
    target = await uow.users.lock_for_update(user_id)
    if target is None:
        await _reject(uow, user_id=actor_id, action="user_activate", occurred_at=now)
        raise UserNotFound()

    target.is_active = True
    target.updated_at = now
    _record_event(uow, user_id=target.id, action="user_activate", result="success", occurred_at=now)
    await uow.commit()
    return to_user_read(target, now=now)


async def unlock_user(
    uow: UnitOfWork,
    *,
    actor_id: uuid.UUID,
    user_id: uuid.UUID,
) -> UserRead:
    """RF-027: desbloqueo inmediato con reinicio de contador y ventana."""
    await uow.rollback()
    now = utcnow()
    target = await uow.users.lock_for_update(user_id)
    if target is None:
        await _reject(uow, user_id=actor_id, action="account_unlock", occurred_at=now)
        raise UserNotFound()

    target.failed_attempts = 0
    target.failed_attempt_window_started_at = None
    target.locked_until = None
    target.updated_at = now
    _record_event(
        uow,
        user_id=target.id,
        action="account_unlock",
        result="success",
        occurred_at=now,
    )
    await uow.commit()
    return to_user_read(target, now=now)


async def reset_user_password(
    uow: UnitOfWork,
    *,
    actor_id: uuid.UUID,
    user_id: uuid.UUID,
    temporary_password: str,
) -> UserRead:
    """RF-049..RF-054: temporal valida, revoca sesiones y exige cambio."""
    await uow.rollback()
    now = utcnow()
    target = await uow.users.lock_for_update(user_id)
    if target is None:
        await _reject(uow, user_id=actor_id, action="password_reset", occurred_at=now)
        raise UserNotFound()

    if target.id == actor_id:
        await _reject(uow, user_id=target.id, action="password_reset", occurred_at=now)
        raise SelfPasswordResetForbidden()

    if not security.password_meets_policy(
        temporary_password,
        username=target.username,
        display_name=target.display_name,
    ):
        await _reject(uow, user_id=target.id, action="password_reset", occurred_at=now)
        raise PasswordPolicyViolation()

    target.password_hash = security.hash_password(temporary_password)
    target.must_change_password = True
    target.updated_at = now
    await uow.auth_sessions.revoke_all_for_user(target.id, now)
    await uow.refresh_tokens.revoke_all_for_user(target.id, now)
    _record_event(
        uow, user_id=target.id, action="password_reset", result="success", occurred_at=now
    )
    _record_event(
        uow,
        user_id=target.id,
        action="session_revoke",
        result="success",
        occurred_at=now,
    )
    await uow.commit()
    return to_user_read(target, now=now)


async def initialize_first_admin(
    uow: UnitOfWork,
    settings: Settings,
    *,
    platform_token: str | None,
    username: str,
    display_name: str,
    password: str,
) -> User:
    """RF-047/RF-048: operacion de plataforma fuera de la API publica.

    Exige autorizacion de plataforma, rechaza si ya existe un `admin` activo y
    registra el resultado `success`/`rejected` en `security_events`.
    """
    now = utcnow()
    expected = settings.platform_admin_token
    authorized = (
        bool(expected)
        and bool(expected.strip())
        and bool(platform_token)
        and hmac.compare_digest(platform_token.encode("utf-8"), expected.encode("utf-8"))
    )
    if not authorized:
        await _reject(uow, user_id=None, action="first_admin_init", occurred_at=now)
        raise PlatformAuthorizationRequired()

    if await uow.users.count_active_admins() > 0:
        await _reject(uow, user_id=None, action="first_admin_init", occurred_at=now)
        raise FirstAdminAlreadyExists()

    clean_username = username.strip()
    clean_display_name = display_name.strip()
    if (
        not clean_username
        or len(clean_username) > 64
        or not clean_display_name
        or len(clean_display_name) > 200
    ):
        await _reject(uow, user_id=None, action="first_admin_init", occurred_at=now)
        raise FirstAdminInitRejected(
            "El nombre de usuario y el nombre visible no pueden estar vacios."
        )

    normalized = security.normalize_username(clean_username)
    if await uow.users.get_by_normalized_username(normalized) is not None:
        await _reject(uow, user_id=None, action="first_admin_init", occurred_at=now)
        raise UsernameConflict()

    if not security.password_meets_policy(
        password, username=clean_username, display_name=clean_display_name
    ):
        await _reject(uow, user_id=None, action="first_admin_init", occurred_at=now)
        raise PasswordPolicyViolation()

    user = User(
        username=clean_username,
        display_name=clean_display_name,
        role="admin",
        password_hash=security.hash_password(password),
        must_change_password=False,
        is_active=True,
        failed_attempts=0,
        failed_attempt_window_started_at=None,
        locked_until=None,
        created_at=now,
        updated_at=now,
    )
    uow.users.add(user)
    try:
        await uow.session.flush()
    except IntegrityError:
        await uow.rollback()
        await _reject(uow, user_id=None, action="first_admin_init", occurred_at=now)
        raise FirstAdminInitRejected(
            "No se pudo inicializar el primer administrador por un conflicto de datos."
        ) from None

    _record_event(
        uow,
        user_id=user.id,
        action="first_admin_init",
        result="success",
        occurred_at=now,
    )
    await uow.commit()
    return user
