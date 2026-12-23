"""Dependencias HTTP: sesion, unidad de trabajo y operador autenticado."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import Forbidden, Unauthorized
from app.core.security import decode_access_token, matches_dev_login
from app.db.models import User
from app.repositories.sqlalchemy import UnitOfWork

bearer_scheme = HTTPBearer(auto_error=False)


def get_app_settings(request: Request) -> Settings:
    return request.app.state.settings


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    session_factory = request.app.state.session_factory
    async with session_factory() as session:
        yield session


async def get_unit_of_work(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> UnitOfWork:
    return UnitOfWork(session)


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    uow: Annotated[UnitOfWork, Depends(get_unit_of_work)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise Unauthorized("Se requiere un token de acceso valido.")

    if matches_dev_login(credentials.credentials, settings):
        user = await uow.users.get_by_username(settings.dev_operator_username)
        if user is None:
            raise Unauthorized(
                "El operador de desarrollo no existe. "
                f"Crea el usuario '{settings.dev_operator_username}'."
            )
        if not user.is_active:
            raise Forbidden("El usuario no tiene permiso para registrar ingresos.")
        return user

    payload = decode_access_token(credentials.credentials, settings)
    user = await uow.users.get_by_username(payload["sub"])
    if user is None:
        raise Unauthorized("Se requiere un token de acceso valido.")
    if not user.is_active:
        raise Forbidden("El usuario no tiene permiso para registrar ingresos.")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
UnitOfWorkDep = Annotated[UnitOfWork, Depends(get_unit_of_work)]
