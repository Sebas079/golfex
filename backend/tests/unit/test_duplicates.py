"""T-013: duplicados, historial y auditoria (RF-005, RF-006, RF-013, RF-015)."""

from __future__ import annotations

import pytest

from app.core.errors import DuplicateReception
from app.repositories.sqlalchemy import UnitOfWork
from app.schemas.reception import ScanReceptionRequest
from app.services.receptions import scan_reception


def _scan(**overrides: object) -> ScanReceptionRequest:
    data: dict[str, object] = {"id": "4212345678"}
    data.update(overrides)
    return ScanReceptionRequest(**data)


async def test_first_scan_creates_package_and_audited_reception(ctx, operator) -> None:
    async with ctx.factory() as session:
        uow = UnitOfWork(session)
        outcome = await scan_reception(
            uow, operator, _scan(hash_code="hash-1", security_digit="0421")
        )

    assert outcome.package.tracking_code == "4212345678"
    assert outcome.package.ml_id == "4212345678"
    assert outcome.package.hash_code == "hash-1"
    assert outcome.package.security_digit == "0421"
    assert outcome.reception.user_id == operator.id
    assert outcome.reception.source == "qr"
    assert outcome.reception.duplicate_confirmed is False
    assert outcome.reception.occurred_at is not None


async def test_duplicate_warns_without_writing(ctx, operator) -> None:
    async with ctx.factory() as session:
        uow = UnitOfWork(session)
        first = await scan_reception(uow, operator, _scan())

    async with ctx.factory() as session:
        uow = UnitOfWork(session)
        with pytest.raises(DuplicateReception) as excinfo:
            await scan_reception(uow, operator, _scan())

        remaining = await uow.receptions.list_for_package(first.package.id)

    assert excinfo.value.extra["requires_confirmation"] is True
    assert excinfo.value.extra["previous_reception"]["id"] == str(first.reception.id)
    assert len(remaining) == 1


async def test_confirmed_duplicate_creates_new_reception_and_keeps_history(
    ctx, operator
) -> None:
    async with ctx.factory() as session:
        uow = UnitOfWork(session)
        first = await scan_reception(uow, operator, _scan())

    async with ctx.factory() as session:
        uow = UnitOfWork(session)
        second = await scan_reception(
            uow, operator, _scan(confirm_duplicate=True, hash_code="hash-2")
        )
        history = await uow.receptions.list_for_package(first.package.id)

    assert second.reception.duplicate_confirmed is True
    assert second.reception.previous_reception_id == first.reception.id
    assert second.package.hash_code == "hash-2"
    assert [reception.id for reception in history] == [first.reception.id, second.reception.id]


async def test_scan_with_unknown_sender_leaves_package_unassociated(ctx, operator) -> None:
    async with ctx.factory() as session:
        uow = UnitOfWork(session)
        outcome = await scan_reception(uow, operator, _scan(sender_id="NO-EXISTE"))

    assert outcome.package.client_id is None
    assert outcome.client is None


async def test_scan_associates_known_sender(ctx, operator, client_factory) -> None:
    client = await client_factory()

    async with ctx.factory() as session:
        uow = UnitOfWork(session)
        outcome = await scan_reception(uow, operator, _scan(sender_id=client.external_id))

    assert outcome.package.client_id == client.id
    assert outcome.client is not None
    assert outcome.client.id == client.id
