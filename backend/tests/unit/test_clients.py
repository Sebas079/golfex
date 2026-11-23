"""T-013: reglas de cliente externo y busqueda (RF-003, RF-004, RF-009, RF-011)."""

from __future__ import annotations

from app.repositories.sqlalchemy import UnitOfWork
from app.services.clients import (
    GENERIC_CLIENT_NAME,
    get_or_create_external_client,
    get_or_create_generic_client,
    resolve_sender_client,
    search_clients,
)


async def test_resolve_known_sender(ctx, client_factory) -> None:
    client = await client_factory()

    async with ctx.factory() as session:
        uow = UnitOfWork(session)
        resolved = await resolve_sender_client(uow, client.external_id)

    assert resolved is not None
    assert resolved.id == client.id


async def test_unknown_sender_stays_external(ctx) -> None:
    async with ctx.factory() as session:
        uow = UnitOfWork(session)
        resolved = await resolve_sender_client(uow, "NO-EXISTE")

    assert resolved is None


async def test_external_client_is_reused_by_external_id(ctx) -> None:
    async with ctx.factory() as session:
        uow = UnitOfWork(session)
        first = await get_or_create_external_client(uow, "Distribuidora Sur", "EXT-4471")
        await uow.commit()

    async with ctx.factory() as session:
        uow = UnitOfWork(session)
        second = await get_or_create_external_client(uow, "Otro nombre", "EXT-4471")
        await uow.commit()

    assert first.id == second.id
    assert second.name == "Distribuidora Sur"


async def test_generic_client_is_singleton(ctx) -> None:
    async with ctx.factory() as session:
        uow = UnitOfWork(session)
        first = await get_or_create_generic_client(uow)
        await uow.commit()

    async with ctx.factory() as session:
        uow = UnitOfWork(session)
        second = await get_or_create_generic_client(uow)

    assert first.id == second.id
    assert second.name == GENERIC_CLIENT_NAME
    assert second.client_kind == "generic"
    assert second.external_id is None


async def test_search_clients_by_name_and_external_id(ctx, client_factory) -> None:
    await client_factory(name="Distribuidora Sur", external_id="EXT-4471", client_kind="external")
    await client_factory(name="Mercado Libre", external_id="ML-SENDER-99887")

    async with ctx.factory() as session:
        uow = UnitOfWork(session)
        by_name = await search_clients(uow, "distribuidora", None, 1, 20)
        by_external = await search_clients(uow, None, "ML-SENDER-99887", 1, 20)
        empty = await search_clients(uow, "inexistente", None, 1, 20)

    assert by_name.total == 1
    assert by_name.items[0].external_id == "EXT-4471"
    assert by_external.total == 1
    assert by_external.items[0].name == "Mercado Libre"
    assert empty.total == 0
