"""Endpoints de gestion de usuarios por `admin` (SPEC-006 T-008, T-010)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Query, Request, Response, status

from app.api.deps import (
    UnitOfWorkDep,
    UsersManageUser,
    UsersResetPasswordUser,
)
from app.schemas.common import Problem
from app.schemas.user import (
    AdminPasswordResetRequest,
    UserCreateRequest,
    UserPage,
    UserRead,
    UserRole,
    UserUpdateRequest,
)
from app.services.users import (
    activate_user,
    create_user,
    deactivate_user,
    list_users,
    reset_user_password,
    unlock_user,
    update_user,
)

router = APIRouter(prefix="/users", tags=["users"])

_PROBLEM_RESPONSES = {
    401: {"model": Problem, "description": "No autenticado."},
    403: {"model": Problem, "description": "Permiso o CSRF invalido."},
    422: {"model": Problem, "description": "Cuerpo o parametros invalidos."},
}


def _set_location(request: Request, response: Response, user_id: uuid.UUID) -> None:
    prefix = request.app.state.settings.api_prefix
    response.headers["Location"] = f"{prefix}/users/{user_id}"


@router.get(
    "",
    response_model=UserPage,
    responses=_PROBLEM_RESPONSES,
)
async def list_users_endpoint(
    uow: UnitOfWorkDep,
    _auth: UsersManageUser,
    search: str | None = Query(default=None, min_length=1, max_length=200),
    role: UserRole | None = None,
    is_active: bool | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> UserPage:
    """RF-039: listado paginado sin hashes ni tokens."""
    return await list_users(
        uow,
        search=search,
        role=role,
        is_active=is_active,
        page=page,
        page_size=page_size,
    )


@router.post(
    "",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    responses={
        **_PROBLEM_RESPONSES,
        409: {
            "model": Problem,
            "description": "Nombre de usuario duplicado (username_conflict).",
        },
    },
)
async def create_user_endpoint(
    payload: UserCreateRequest,
    request: Request,
    response: Response,
    auth: UsersManageUser,
    uow: UnitOfWorkDep,
) -> UserRead:
    """RF-035..RF-038: alta por `admin`; la cuenta nace activa."""
    created = await create_user(
        uow,
        actor_id=auth.user.id,
        username=payload.username,
        display_name=payload.display_name,
        role=payload.role,
        initial_password=payload.initial_password,
    )
    _set_location(request, response, created.id)
    return created


@router.patch(
    "/{user_id}",
    response_model=UserRead,
    responses={
        **_PROBLEM_RESPONSES,
        404: {"model": Problem, "description": "Usuario inexistente."},
        409: {
            "model": Problem,
            "description": (
                "Proteccion de administradores "
                "(self_admin_role_removal_forbidden o last_admin_protection)."
            ),
        },
    },
)
async def update_user_endpoint(
    user_id: uuid.UUID,
    payload: UserUpdateRequest,
    auth: UsersManageUser,
    uow: UnitOfWorkDep,
) -> UserRead:
    """RF-040, RF-045, RF-046: edita nombre visible y/o rol."""
    return await update_user(
        uow,
        actor_id=auth.user.id,
        user_id=user_id,
        display_name=payload.display_name,
        role=payload.role,
    )


@router.post(
    "/{user_id}/deactivate",
    response_model=UserRead,
    responses={
        **_PROBLEM_RESPONSES,
        404: {"model": Problem, "description": "Usuario inexistente."},
        409: {
            "model": Problem,
            "description": (
                "Proteccion de administradores "
                "(self_deactivation_forbidden o last_admin_protection)."
            ),
        },
    },
)
async def deactivate_user_endpoint(
    user_id: uuid.UUID,
    auth: UsersManageUser,
    uow: UnitOfWorkDep,
) -> UserRead:
    """RF-041, RF-043, RF-044, RF-046: desactiva sin borrar y revoca sesiones."""
    return await deactivate_user(uow, actor_id=auth.user.id, user_id=user_id)


@router.post(
    "/{user_id}/activate",
    response_model=UserRead,
    responses={
        **_PROBLEM_RESPONSES,
        404: {"model": Problem, "description": "Usuario inexistente."},
    },
)
async def activate_user_endpoint(
    user_id: uuid.UUID,
    auth: UsersManageUser,
    uow: UnitOfWorkDep,
) -> UserRead:
    """RF-042: reactiva una cuenta sin restaurar sesiones revocadas."""
    return await activate_user(uow, actor_id=auth.user.id, user_id=user_id)


@router.post(
    "/{user_id}/unlock",
    response_model=UserRead,
    responses={
        **_PROBLEM_RESPONSES,
        404: {"model": Problem, "description": "Usuario inexistente."},
    },
)
async def unlock_user_endpoint(
    user_id: uuid.UUID,
    auth: UsersManageUser,
    uow: UnitOfWorkDep,
) -> UserRead:
    """RF-027: desbloquea la cuenta de inmediato para un `admin`."""
    return await unlock_user(uow, actor_id=auth.user.id, user_id=user_id)


@router.post(
    "/{user_id}/reset-password",
    response_model=UserRead,
    responses={
        **_PROBLEM_RESPONSES,
        404: {"model": Problem, "description": "Usuario inexistente."},
        409: {
            "model": Problem,
            "description": (
                "El admin intento restablecer su propia contrasena "
                "(self_password_reset_forbidden)."
            ),
        },
    },
)
async def reset_user_password_endpoint(
    user_id: uuid.UUID,
    payload: AdminPasswordResetRequest,
    auth: UsersResetPasswordUser,
    response: Response,
    uow: UnitOfWorkDep,
) -> UserRead:
    """RF-049..RF-054: temporal valida, revoca sesiones y exige cambio."""
    result = await reset_user_password(
        uow,
        actor_id=auth.user.id,
        user_id=user_id,
        temporary_password=payload.temporary_password,
    )
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"
    return result
