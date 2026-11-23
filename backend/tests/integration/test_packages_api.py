"""T-015: consultas, asociacion y carreras de concurrencia (RF-004, RF-005, RF-006).

La carrera real se prueba de dos formas deterministas:
1. El indice unico `uq_receptions_first_per_package` rechaza un segundo ingreso
   original a nivel de base.
2. El servicio traduce esa violacion a `409 duplicate_package`, forzando que la
   lectura inicial no vea el ingreso que otro operador acaba de crear.
"""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy.exc import IntegrityError

from app.db.models import Reception
from app.repositories.sqlalchemy import UnitOfWork
from app.repositories.sqlalchemy import PackageRepository, ReceptionRepository

SCAN = {"id": "4212345678", "sender_id": "ML-SENDER-99887"}


async def _scan(ctx, headers, **overrides):
    return await ctx.client.post(
        "/api/v1/receptions/scan", json={**SCAN, **overrides}, headers=headers
    )


async def test_list_packages_filters_by_tracking_code(ctx, auth_headers) -> None:
    await _scan(ctx, auth_headers)
    await _scan(ctx, auth_headers, id="9999000011")

    response = await ctx.client.get(
        "/api/v1/packages", params={"tracking_code": "4212345678"}, headers=auth_headers
    )

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["tracking_code"] == "4212345678"
    assert body["page"] == 1
    assert body["page_size"] == 20


async def test_package_detail_includes_history(ctx, auth_headers) -> None:
    created = await _scan(ctx, auth_headers)
    package_id = created.json()["package"]["id"]
    await _scan(ctx, auth_headers, confirm_duplicate=True)

    response = await ctx.client.get(
        f"/api/v1/packages/{package_id}", headers=auth_headers
    )

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == package_id
    assert len(body["receptions"]) == 2
    assert body["receptions"][0]["duplicate_confirmed"] is False
    assert body["receptions"][1]["duplicate_confirmed"] is True


async def test_package_detail_not_found(ctx, auth_headers) -> None:
    response = await ctx.client.get(
        f"/api/v1/packages/{uuid.uuid4()}", headers=auth_headers
    )

    assert response.status_code == 404
    assert response.json()["code"] == "package_not_found"


async def test_invalid_uuid_is_validation_error(ctx, auth_headers) -> None:
    response = await ctx.client.get("/api/v1/packages/no-es-uuid", headers=auth_headers)

    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"


async def test_associate_existing_client(ctx, auth_headers, client_factory) -> None:
    client = await client_factory()
    created = await _scan(ctx, auth_headers, sender_id=None)
    package_id = created.json()["package"]["id"]
    assert created.json()["is_external"] is True

    response = await ctx.client.post(
        f"/api/v1/packages/{package_id}/associate-client",
        json={"client_id": str(client.id)},
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert response.json()["client"]["id"] == str(client.id)
    assert response.json()["is_external"] is False


async def test_associate_external_client_by_id(ctx, auth_headers) -> None:
    created = await _scan(ctx, auth_headers, sender_id=None)
    package_id = created.json()["package"]["id"]

    response = await ctx.client.post(
        f"/api/v1/packages/{package_id}/associate-client",
        json={"client_name": "Distribuidora Sur", "client_external_id": "EXT-4471"},
        headers=auth_headers,
    )

    assert response.status_code == 200
    client = response.json()["client"]
    assert client["client_kind"] == "external"
    assert client["external_id"] == "EXT-4471"


async def test_associate_without_external_id_uses_generic(ctx, auth_headers) -> None:
    created = await _scan(ctx, auth_headers, sender_id=None)
    package_id = created.json()["package"]["id"]

    response = await ctx.client.post(
        f"/api/v1/packages/{package_id}/associate-client",
        json={"client_name": "Consumidor final"},
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert response.json()["client"]["client_kind"] == "generic"


async def test_associate_twice_is_conflict(ctx, auth_headers, client_factory) -> None:
    client = await client_factory()
    created = await _scan(ctx, auth_headers)
    package_id = created.json()["package"]["id"]

    response = await ctx.client.post(
        f"/api/v1/packages/{package_id}/associate-client",
        json={"client_id": str(client.id)},
        headers=auth_headers,
    )

    assert response.status_code == 409
    assert response.json()["code"] == "package_already_associated"


async def test_associate_unknown_client_is_not_found(ctx, auth_headers) -> None:
    created = await _scan(ctx, auth_headers, sender_id=None)
    package_id = created.json()["package"]["id"]

    response = await ctx.client.post(
        f"/api/v1/packages/{package_id}/associate-client",
        json={"client_id": str(uuid.uuid4())},
        headers=auth_headers,
    )

    assert response.status_code == 404
    assert response.json()["code"] == "client_not_found"


async def test_clients_search_endpoint(ctx, auth_headers, client_factory) -> None:
    await client_factory(name="Distribuidora Sur", external_id="EXT-4471", client_kind="external")

    response = await ctx.client.get(
        "/api/v1/clients", params={"search": "distribuidora"}, headers=auth_headers
    )

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["external_id"] == "EXT-4471"


async def test_db_rejects_two_original_receptions(ctx, operator, auth_headers) -> None:
    created = await ctx.client.post(
        "/api/v1/receptions/scan", json=SCAN, headers=auth_headers
    )
    package_id = uuid.UUID(created.json()["package"]["id"])

    async with ctx.factory() as session:
        session.add(
            Reception(
                package_id=package_id,
                user_id=operator.id,
                source="qr",
                duplicate_confirmed=False,
            )
        )
        with pytest.raises(IntegrityError):
            await session.commit()


async def test_scan_translates_race_to_duplicate_conflict(
    ctx, auth_headers, monkeypatch
) -> None:
    first = await _scan(ctx, auth_headers)
    assert first.status_code == 201

    real = ReceptionRepository.latest_for_package
    calls = {"count": 0}

    async def stale_first_read(self, package_id):
        calls["count"] += 1
        if calls["count"] == 1:
            return None
        return await real(self, package_id)

    monkeypatch.setattr(ReceptionRepository, "latest_for_package", stale_first_read)

    raced = await _scan(ctx, auth_headers)

    assert raced.status_code == 409
    assert raced.json()["code"] == "duplicate_package"
    assert calls["count"] >= 2


async def test_scan_translates_package_creation_race(
    ctx, auth_headers, monkeypatch
) -> None:
    first = await _scan(ctx, auth_headers)
    assert first.status_code == 201

    real = PackageRepository.get_by_tracking_or_ml
    calls = {"count": 0}

    async def stale_first_read(self, code):
        calls["count"] += 1
        if calls["count"] == 1:
            return None
        return await real(self, code)

    monkeypatch.setattr(PackageRepository, "get_by_tracking_or_ml", stale_first_read)

    raced = await _scan(ctx, auth_headers)

    assert raced.status_code == 409
    assert raced.json()["code"] == "duplicate_package"
    assert calls["count"] >= 2


async def test_unit_of_work_rollback_discards_changes(ctx, operator) -> None:
    async with ctx.factory() as session:
        uow = UnitOfWork(session)
        reception = Reception(package_id=uuid.uuid4(), user_id=operator.id, source="qr")
        uow.receptions.add(reception)
        await uow.rollback()

    async with ctx.factory() as session:
        uow = UnitOfWork(session)
        rows = await uow.receptions.list_for_package(uuid.uuid4())
        assert list(rows) == []
