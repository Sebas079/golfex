"""Consultas de paquetes y asociacion manual de cliente (RF-004, RF-006)."""

from __future__ import annotations

import uuid

from app.core.errors import (
    ClientNotFound,
    PackageAlreadyAssociated,
    PackageNotFound,
)
from app.db.models import utcnow
from app.repositories.sqlalchemy import UnitOfWork
from app.schemas.package import PackageDetail, PackagePage, to_package_detail, to_package_summary
from app.schemas.reception import (
    AssociateExistingClientRequest,
    AssociateExternalClientRequest,
)
from app.services.clients import get_or_create_external_client, get_or_create_generic_client


async def list_packages(
    uow: UnitOfWork, tracking_code: str | None, page: int, page_size: int
) -> PackagePage:
    offset = (page - 1) * page_size
    rows, total = await uow.packages.list(tracking_code, offset, page_size)
    return PackagePage(
        items=[to_package_summary(package) for package in rows],
        page=page,
        page_size=page_size,
        total=total,
    )


async def get_package_detail(uow: UnitOfWork, package_id: uuid.UUID) -> PackageDetail:
    package = await uow.packages.get(package_id)
    if package is None:
        raise PackageNotFound("No existe un paquete con el identificador indicado.")

    client = await uow.clients.get(package.client_id) if package.client_id else None
    receptions = await uow.receptions.list_for_package(package.id)
    users = await uow.users.get_many({reception.user_id for reception in receptions})
    return to_package_detail(package, client, list(receptions), users)


async def associate_client(
    uow: UnitOfWork,
    package_id: uuid.UUID,
    payload: AssociateExistingClientRequest | AssociateExternalClientRequest,
) -> PackageDetail:
    package = await uow.packages.get(package_id)
    if package is None:
        raise PackageNotFound("No existe un paquete con el identificador indicado.")
    if package.client_id is not None:
        raise PackageAlreadyAssociated("Solo los paquetes externos sin cliente pueden asociarse.")

    if isinstance(payload, AssociateExistingClientRequest):
        client = await uow.clients.get(payload.client_id)
        if client is None:
            raise ClientNotFound("No existe un cliente con el identificador indicado.")
    elif payload.client_external_id:
        client = await get_or_create_external_client(
            uow, payload.client_name, payload.client_external_id
        )
    else:
        client = await get_or_create_generic_client(uow)

    package.client_id = client.id
    package.updated_at = utcnow()
    await uow.commit()
    return await get_package_detail(uow, package.id)
