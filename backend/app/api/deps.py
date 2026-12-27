"""Dependencias HTTP: sesion, autenticacion, CSRF y RBAC (SPEC-006)."""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from ipaddress import IPv4Address, IPv6Address, ip_address
from typing import Annotated, Literal

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import CsrfInvalid, Forbidden, TooManyRequests, Unauthorized
from app.core.rate_limit import LoginRateLimiter
from app.core.rbac import Capability, has_capability
from app.core.security import (
    AccessTokenClaims,
    csrf_matches,
    decode_access_token,
    matches_dev_login,
    normalize_username,
)
from app.db.models import SecurityEvent, User, utcnow
from app.repositories.sqlalchemy import UnitOfWork
from app.schemas.common import ensure_utc

bearer_scheme = HTTPBearer(auto_error=False)

SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS", "TRACE"})
COOKIE_ACCESS = "goflex_access"
COOKIE_REFRESH = "goflex_refresh"
CSRF_HEADER = "X-CSRF-Token"


@dataclass(slots=True)
class AuthContext:
    """Identidad resuelta en cada peticion (RF-015, RF-016, RF-033)."""

    user: User
    method: Literal["cookie", "bearer", "dev"]
    session_id: uuid.UUID | None
    channel: str | None
    effective_role: str

    @property
    def requires_password_change(self) -> bool:
        return bool(self.user.must_change_password) and self.method != "dev"


def get_app_settings(request: Request) -> Settings:
    return request.app.state.settings


def _parse_ip(value: str) -> IPv4Address | IPv6Address | None:
    try:
        return ip_address(value.strip())
    except ValueError:
        return None


def resolve_client_ip(request: Request, settings: Settings) -> str:
    """IP de cliente para el rate limit, confiando en proxies solo si están allowlisted.

    Sin `GOFLEX_TRUSTED_PROXIES` se usa el peer del socket y se ignora por
    completo `X-Forwarded-For` (no spoofeable). Si el peer inmediato es un
    proxy de confianza, se recorre `X-Forwarded-For` de derecha a izquierda y
    se toma el primer salto no confiable; un valor inválido descarta el header.
    En producción (T-026) Nginx debe fijar la IP real y aplicar rate limit de
    borde; el limitador local es por proceso.
    """
    client = request.client
    peer_host = client.host if client is not None and client.host else "unknown"
    networks = settings.parsed_trusted_proxies()
    if not networks:
        return peer_host
    peer = _parse_ip(peer_host)
    if peer is None or not any(peer in network for network in networks):
        return peer_host

    forwarded = request.headers.get("x-forwarded-for")
    if not forwarded:
        return peer_host
    for raw in reversed(forwarded.split(",")):
        candidate = _parse_ip(raw)
        if candidate is None:
            return peer_host
        if any(candidate in network for network in networks):
            continue
        return str(candidate)
    return peer_host


def enforce_login_rate_limit(
    request: Request,
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> None:
    """RF-022/RF-024 (T-014): 30 intentos de login por minuto y por IP.

    Limitador en memoria por proceso, acotado; el borde compartido se cubre
    en T-026/T-032 y la IP de cliente confiable se configura con
    `GOFLEX_TRUSTED_PROXIES`.
    """
    limiter: LoginRateLimiter = request.app.state.login_rate_limiter
    key = resolve_client_ip(request, settings)
    if not limiter.try_acquire(key):
        raise TooManyRequests()


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    session_factory = request.app.state.session_factory
    async with session_factory() as session:
        yield session


async def get_unit_of_work(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> UnitOfWork:
    return UnitOfWork(session)


async def _resolve_access_token(
    *,
    claims: AccessTokenClaims,
    uow: UnitOfWork,
    expected_channel: str | None,
) -> tuple[User, uuid.UUID, str]:
    try:
        session_id = uuid.UUID(claims.sid)
    except ValueError as exc:
        raise Unauthorized("Se requiere un token de acceso valido.") from exc

    session = await uow.auth_sessions.get(session_id)
    now = utcnow()
    if (
        session is None
        or session.revoked_at is not None
        or ensure_utc(session.absolute_expires_at) <= now
    ):
        raise Unauthorized("Se requiere un token de acceso valido.")
    if expected_channel is not None and session.channel != expected_channel:
        raise Unauthorized("Se requiere un token de acceso valido.")

    user = await uow.users.get_by_normalized_username(claims.sub)
    if user is None or session.user_id != user.id or not user.is_active:
        raise Unauthorized("Se requiere un token de acceso valido.")

    return user, session_id, session.channel


async def get_auth_context(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    uow: Annotated[UnitOfWork, Depends(get_unit_of_work)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> AuthContext:
    """Resuelve la sesion desde Bearer/desarrollo o cookie web y valida CSRF.

    El rol efectivo se lee de la fila del usuario en cada peticion (RF-033,
    RF-034). El token simple de desarrollo queda limitado al rol `operador`
    aunque la fila tuviera otro rol (RF-064).
    """
    if credentials is not None and credentials.scheme.lower() == "bearer":
        token = credentials.credentials
        if matches_dev_login(token, settings):
            dev_user = await uow.users.get_by_normalized_username(
                normalize_username(settings.dev_operator_username)
            )
            if dev_user is None or not dev_user.is_active:
                raise Unauthorized("El operador de desarrollo no existe o esta inactivo.")
            return AuthContext(
                user=dev_user,
                method="dev",
                session_id=None,
                channel=None,
                effective_role="operador",
            )

        claims = decode_access_token(token, settings)
        user, session_id, channel = await _resolve_access_token(
            claims=claims, uow=uow, expected_channel=None
        )
        return AuthContext(
            user=user,
            method="bearer",
            session_id=session_id,
            channel=channel,
            effective_role=user.role,
        )

    if credentials is not None:
        raise Unauthorized("Se requiere un token de acceso valido.")

    cookie_token = request.cookies.get(COOKIE_ACCESS)
    if not cookie_token:
        raise Unauthorized("Se requiere un token de acceso valido.")

    claims = decode_access_token(cookie_token, settings)
    user, session_id, channel = await _resolve_access_token(
        claims=claims, uow=uow, expected_channel="web"
    )
    auth_session = await uow.auth_sessions.get(session_id)
    if auth_session is None or auth_session.csrf_token_hash is None:  # pragma: no cover
        raise Unauthorized("Se requiere un token de acceso valido.")

    if request.method.upper() not in SAFE_METHODS:
        provided = request.headers.get(CSRF_HEADER)
        if not csrf_matches(provided, auth_session.csrf_token_hash):
            raise CsrfInvalid()

    return AuthContext(
        user=user,
        method="cookie",
        session_id=session_id,
        channel=channel,
        effective_role=user.role,
    )


async def _record_permission_denied(uow: UnitOfWork, user_id: uuid.UUID) -> None:
    """Registra el rechazo por permisos en una transaccion propia (RF-066)."""
    await uow.rollback()
    uow.security_events.add(
        SecurityEvent(
            user_id=user_id,
            action="permission_denied",
            result="rejected",
            occurred_at=utcnow(),
        )
    )
    await uow.commit()


def require_capability(
    capability: Capability,
) -> Callable[..., Awaitable[AuthContext]]:
    """Fabrica una dependencia RBAC con denegacion por defecto (RF-030..RF-032)."""

    async def dependency(
        auth: Annotated[AuthContext, Depends(get_auth_context)],
        uow: Annotated[UnitOfWork, Depends(get_unit_of_work)],
    ) -> AuthContext:
        user_id = auth.user.id
        if auth.requires_password_change and capability not in (
            Capability.AUTH_PASSWORD,
            Capability.AUTH_SESSION,
        ):
            await _record_permission_denied(uow, user_id)
            raise Forbidden("El usuario no tiene permiso para realizar esta operación.")
        if not has_capability(auth.effective_role, capability):
            await _record_permission_denied(uow, user_id)
            raise Forbidden("El usuario no tiene permiso para realizar esta operación.")
        return auth

    return dependency


def _capability_dependency(
    capability: Capability,
) -> Callable[..., Awaitable[AuthContext]]:
    return require_capability(capability)


ReceptionUser = Annotated[
    AuthContext, Depends(_capability_dependency(Capability.RECEPTION_REGISTER))
]
PackagesReadUser = Annotated[AuthContext, Depends(_capability_dependency(Capability.PACKAGES_READ))]
AssociateClientUser = Annotated[
    AuthContext, Depends(_capability_dependency(Capability.PACKAGES_ASSOCIATE_CLIENT))
]
ClientsSearchUser = Annotated[
    AuthContext, Depends(_capability_dependency(Capability.CLIENTS_SEARCH))
]
OwnPasswordUser = Annotated[AuthContext, Depends(_capability_dependency(Capability.AUTH_PASSWORD))]
UsersManageUser = Annotated[AuthContext, Depends(_capability_dependency(Capability.USERS_MANAGE))]
UsersResetPasswordUser = Annotated[
    AuthContext, Depends(_capability_dependency(Capability.USERS_RESET_PASSWORD))
]
CurrentAuth = Annotated[AuthContext, Depends(get_auth_context)]
UnitOfWorkDep = Annotated[UnitOfWork, Depends(get_unit_of_work)]
