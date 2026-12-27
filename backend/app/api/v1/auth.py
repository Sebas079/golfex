"""Endpoints de autenticacion y sesiones (SPEC-006 T-001..T-007)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response, status

from app.api.deps import (
    COOKIE_ACCESS,
    COOKIE_REFRESH,
    CSRF_HEADER,
    CurrentAuth,
    OwnPasswordUser,
    UnitOfWorkDep,
    enforce_login_rate_limit,
    get_app_settings,
)
from app.core.config import Settings
from app.core.errors import Unauthorized
from app.db.models import utcnow
from app.schemas.auth import (
    ChangePasswordRequest,
    LoginRequest,
    RefreshTokenRequest,
    TokenPairResponse,
    WebSessionResponse,
    to_token_pair_response,
    to_web_session_response,
)
from app.schemas.common import Problem
from app.services.auth import (
    AuthSessionResult,
    change_own_password,
    login,
    logout_session,
    refresh_session,
)

router = APIRouter(prefix="/auth", tags=["auth"])

SettingsDep = Annotated[Settings, Depends(get_app_settings)]

_PROBLEM_RESPONSES = {
    401: {"model": Problem, "description": "No autenticado o credenciales invalidas."},
    403: {"model": Problem, "description": "Permiso o CSRF invalido."},
    422: {"model": Problem, "description": "Cuerpo invalido."},
}
_LOGIN_PROBLEM_RESPONSES = {
    **_PROBLEM_RESPONSES,
    429: {"model": Problem, "description": "Limite de 30 intentos de login por minuto por IP."},
}


def _set_no_store(response: Response) -> None:
    """Evita que proxies/navegadores cacheen respuestas con tokens o CSRF."""
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"


def _set_session_cookies(
    response: Response,
    *,
    result: AuthSessionResult,
    settings: Settings,
) -> None:
    _set_no_store(response)
    now = utcnow()
    access_max_age = max(1, int((result.access_token_expires_at - now).total_seconds()))
    refresh_max_age = max(1, int((result.absolute_expires_at - now).total_seconds()))
    response.set_cookie(
        key=COOKIE_ACCESS,
        value=result.access_token,
        max_age=access_max_age,
        path=settings.api_prefix,
        secure=True,
        httponly=True,
        samesite="strict",
    )
    response.set_cookie(
        key=COOKIE_REFRESH,
        value=result.refresh_token,
        max_age=refresh_max_age,
        path=settings.api_prefix,
        secure=True,
        httponly=True,
        samesite="strict",
    )


def _clear_session_cookies(response: Response, settings: Settings) -> None:
    for key in (COOKIE_ACCESS, COOKIE_REFRESH):
        response.delete_cookie(
            key=key,
            path=settings.api_prefix,
            secure=True,
            httponly=True,
            samesite="strict",
        )


def _web_response(result: AuthSessionResult) -> WebSessionResponse:
    if result.csrf_token is None:  # pragma: no cover - web siempre emite CSRF
        raise Unauthorized("Se requiere un token de acceso valido.")
    return to_web_session_response(
        user=result.user,
        access_token_expires_at=result.access_token_expires_at,
        absolute_expires_at=result.absolute_expires_at,
        csrf_token=result.csrf_token,
    )


def _android_response(result: AuthSessionResult) -> TokenPairResponse:
    return to_token_pair_response(
        user=result.user,
        access_token=result.access_token,
        access_token_expires_at=result.access_token_expires_at,
        refresh_token=result.refresh_token,
        refresh_token_expires_at=result.refresh_token_expires_at,
        absolute_expires_at=result.absolute_expires_at,
    )


@router.post(
    "/web/login",
    response_model=WebSessionResponse,
    responses=_LOGIN_PROBLEM_RESPONSES,
    dependencies=[Depends(enforce_login_rate_limit)],
)
async def login_web_endpoint(
    payload: LoginRequest,
    response: Response,
    uow: UnitOfWorkDep,
    settings: SettingsDep,
) -> WebSessionResponse:
    result = await login(
        uow,
        settings,
        username=payload.username,
        password=payload.password,
        channel="web",
    )
    _set_session_cookies(response, result=result, settings=settings)
    return _web_response(result)


@router.post(
    "/android/login",
    response_model=TokenPairResponse,
    responses=_LOGIN_PROBLEM_RESPONSES,
    dependencies=[Depends(enforce_login_rate_limit)],
)
async def login_android_endpoint(
    payload: LoginRequest,
    response: Response,
    uow: UnitOfWorkDep,
    settings: SettingsDep,
) -> TokenPairResponse:
    result = await login(
        uow,
        settings,
        username=payload.username,
        password=payload.password,
        channel="android",
    )
    _set_no_store(response)
    return _android_response(result)


@router.post(
    "/web/refresh",
    response_model=WebSessionResponse,
    responses=_PROBLEM_RESPONSES,
)
async def refresh_web_endpoint(
    request: Request,
    response: Response,
    uow: UnitOfWorkDep,
    settings: SettingsDep,
) -> WebSessionResponse:
    refresh_token = request.cookies.get(COOKIE_REFRESH)
    csrf_token = request.headers.get(CSRF_HEADER)
    result = await refresh_session(
        uow,
        settings,
        refresh_token=refresh_token,
        channel="web",
        csrf_token=csrf_token,
    )
    _set_session_cookies(response, result=result, settings=settings)
    return _web_response(result)


@router.post(
    "/android/refresh",
    response_model=TokenPairResponse,
    responses=_PROBLEM_RESPONSES,
)
async def refresh_android_endpoint(
    payload: RefreshTokenRequest,
    response: Response,
    uow: UnitOfWorkDep,
    settings: SettingsDep,
) -> TokenPairResponse:
    result = await refresh_session(
        uow,
        settings,
        refresh_token=payload.refresh_token,
        channel="android",
        csrf_token=None,
    )
    _set_no_store(response)
    return _android_response(result)


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=_PROBLEM_RESPONSES,
)
async def logout_endpoint(
    auth: CurrentAuth,
    response: Response,
    uow: UnitOfWorkDep,
    settings: SettingsDep,
) -> None:
    await logout_session(uow, user_id=auth.user.id, session_id=auth.session_id)
    _set_no_store(response)
    if auth.method == "cookie":
        _clear_session_cookies(response, settings)


@router.put(
    "/password",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=_PROBLEM_RESPONSES,
)
async def change_password_endpoint(
    payload: ChangePasswordRequest,
    auth: OwnPasswordUser,
    response: Response,
    uow: UnitOfWorkDep,
    settings: SettingsDep,
) -> None:
    await change_own_password(
        uow,
        user_id=auth.user.id,
        current_password=payload.current_password,
        new_password=payload.new_password,
    )
    _set_no_store(response)
    if auth.method == "cookie":
        _clear_session_cookies(response, settings)
