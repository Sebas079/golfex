"""T-002 / T-005: resolucion de clientes (RF-003, RF-004, RF-009, RF-011).

Reglas:
- `sender_id` conocido -> se asocia (RF-003).
- `sender_id` desconocido o ausente en un QR -> el paquete queda externo sin
  cliente (RF-004); no se inventan clientes desde el QR.
- Carga manual con ID -> cliente externo reutilizable por ID (RF-011).
- Carga manual sin ID -> cliente generico `EXTERNO` unico (RF-011).
"""

from __future__ import annotations

from sqlalchemy.exc import IntegrityError

from app.db.models import Client
from app.repositories.sqlalchemy import UnitOfWork
from app.schemas.client import ClientPage, to_client_read

GENERIC_CLIENT_NAME = "EXTERNO"


async def resolve_sender_client(uow: UnitOfWork, sender_id: str | None) -> Client | None:
    if not sender_id:
        return None
    return await uow.clients.get_by_external_id(sender_id)


async def get_or_create_external_client(
    uow: UnitOfWork, name: str, external_id: str
) -> Client:
    existing = await uow.clients.get_by_external_id(external_id)
    if existing is not None:
        return existing

    client = Client(client_kind="external", name=name, external_id=external_id)
    try:
        async with uow.session.begin_nested():
            uow.clients.add(client)
            await uow.session.flush()
    except IntegrityError:
        # Otro operador creo el mismo externo entre la lectura y el insert.
        existing = await uow.clients.get_by_external_id(external_id)
        if existing is None:
            raise
        return existing
    return client


async def get_or_create_generic_client(uow: UnitOfWork) -> Client:
    existing = await uow.clients.get_generic()
    if existing is not None:
        return existing

    client = Client(
        client_kind="generic", name=GENERIC_CLIENT_NAME, external_id=None
    )
    try:
        async with uow.session.begin_nested():
            uow.clients.add(client)
            await uow.session.flush()
    except IntegrityError:
        existing = await uow.clients.get_generic()
        if existing is None:
            raise
        return existing
    return client


async def resolve_manual_client(
    uow: UnitOfWork, name: str, external_id: str | None
) -> Client:
    if external_id:
        return await get_or_create_external_client(uow, name, external_id)
    return await get_or_create_generic_client(uow)


async def search_clients(
    uow: UnitOfWork,
    search: str | None,
    external_id: str | None,
    page: int,
    page_size: int,
) -> ClientPage:
    offset = (page - 1) * page_size
    rows, total = await uow.clients.search(search, external_id, offset, page_size)
    return ClientPage(
        items=[to_client_read(client) for client in rows],
        page=page,
        page_size=page_size,
        total=total,
    )
