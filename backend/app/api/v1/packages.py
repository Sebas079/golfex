"""Endpoints de consulta y asociacion de paquetes (RF-004, RF-006, RF-014)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Query

from app.api.deps import (
    AssociateClientUser,
    PackagesReadUser,
    UnitOfWorkDep,
)
from app.schemas.common import Problem
from app.schemas.package import PackageDetail, PackagePage
from app.schemas.reception import (
    AssociateExistingClientRequest,
    AssociateExternalClientRequest,
)
from app.services.packages import associate_client, get_package_detail, list_packages

router = APIRouter(prefix="/packages", tags=["packages"])


@router.get("", response_model=PackagePage)
async def list_packages_endpoint(
    uow: UnitOfWorkDep,
    _auth: PackagesReadUser,
    tracking_code: str | None = Query(default=None, min_length=1, max_length=64),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> PackagePage:
    return await list_packages(uow, tracking_code, page, page_size)


@router.get(
    "/{package_id}",
    response_model=PackageDetail,
    responses={404: {"model": Problem, "description": "Paquete inexistente."}},
)
async def get_package_endpoint(
    package_id: uuid.UUID,
    uow: UnitOfWorkDep,
    _auth: PackagesReadUser,
) -> PackageDetail:
    return await get_package_detail(uow, package_id)


@router.post(
    "/{package_id}/associate-client",
    response_model=PackageDetail,
    responses={
        404: {"model": Problem, "description": "Paquete o cliente inexistente."},
        409: {"model": Problem, "description": "El paquete ya tiene cliente."},
        422: {"model": Problem, "description": "Cuerpo invalido."},
    },
)
async def associate_client_endpoint(
    package_id: uuid.UUID,
    payload: AssociateExistingClientRequest | AssociateExternalClientRequest,
    uow: UnitOfWorkDep,
    _auth: AssociateClientUser,
) -> PackageDetail:
    return await associate_client(uow, package_id, payload)
