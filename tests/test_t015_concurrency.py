"""T-015 (RF-005): dos escaneos simultaneos del mismo QR no duplican.

El criterio de aceptacion exige que, ante dos operadores escaneando el mismo
paquete al mismo tiempo, el primero registre y el segundo reciba la advertencia
de duplicado (409) en lugar de crear un segundo ingreso sin confirmacion.

Se usan dos sesiones/UoW independientes con `asyncio.gather` (sin `sleep`).
"""

from __future__ import annotations

import asyncio

from app.core.errors import DuplicateReception, ProblemError
from app.db.models import Package, Reception
from app.repositories.sqlalchemy import PackageRepository, UnitOfWork
from app.schemas.reception import ScanReceptionRequest
from app.services.receptions import scan_reception
from sqlalchemy import func, select

SCAN_URL = "/api/v1/receptions/scan"
SCAN = {"id": "4212345678", "sender_id": "ML-SENDER-99887"}


async def _db_snapshot(ctx) -> dict[str, object]:
    async with ctx.factory() as session:
        packages = list((await session.scalars(select(Package))).all())
        receptions = list((await session.scalars(select(Reception))).all())
    return {
        "packages": [(str(p.id), p.tracking_code, p.ml_id) for p in packages],
        "receptions": [
            (
                str(r.id),
                str(r.package_id),
                r.duplicate_confirmed,
                r.previous_reception_id is not None,
            )
            for r in receptions
        ],
    }


async def _scan_with_own_uow(ctx, tag: str) -> dict[str, object]:
    async with ctx.factory() as session:
        uow = UnitOfWork(session)
        operator = await uow.users.get(ctx.operator.id)
        assert operator is not None
        payload = ScanReceptionRequest(**SCAN)
        try:
            outcome = await scan_reception(uow, operator, payload)
            return {
                "tag": tag,
                "kind": "created",
                "reception_id": str(outcome.reception.id),
                "package_id": str(outcome.package.id),
                "duplicate_confirmed": outcome.reception.duplicate_confirmed,
            }
        except DuplicateReception as exc:
            await session.rollback()
            return {
                "tag": tag,
                "kind": "duplicate",
                "status": exc.status,
                "code": exc.code,
                "previous_reception": exc.extra.get("previous_reception"),
            }
        except ProblemError as exc:
            await session.rollback()
            return {"tag": tag, "kind": "problem", "code": exc.code, "detail": exc.detail}
        except Exception as exc:  # noqa: BLE001 - se reporta como evidencia del defecto
            await session.rollback()
            return {
                "tag": tag,
                "kind": "error",
                "error": f"{type(exc).__name__}: {exc}",
            }


async def test_simultaneous_scans_do_not_create_two_unconfirmed_receptions(ctx) -> None:
    results = await asyncio.gather(
        _scan_with_own_uow(ctx, "operador-A"),
        _scan_with_own_uow(ctx, "operador-B"),
    )
    snapshot = await _db_snapshot(ctx)
    evidence = f"resultados={results} · base={snapshot}"

    created = [item for item in results if item["kind"] == "created"]
    duplicates = [item for item in results if item["kind"] == "duplicate"]

    assert snapshot["packages"] and len(snapshot["packages"]) == 1, evidence
    assert snapshot["receptions"] and len(snapshot["receptions"]) == 1, evidence
    assert len(created) == 1, evidence
    assert len(duplicates) == 1, evidence
    assert all(
        not reception[2] for reception in snapshot["receptions"]
    ), f"se creo un ingreso marcado como confirmado sin confirmacion: {evidence}"

    loser = duplicates[0]
    assert loser["status"] == 409, evidence
    assert loser["code"] == "duplicate_package", evidence
    previous = loser["previous_reception"]
    assert isinstance(previous, dict), evidence
    assert previous["id"] == created[0]["reception_id"], evidence


async def test_simultaneous_http_scans_one_201_one_409(ctx, auth_headers) -> None:
    responses = await asyncio.gather(
        ctx.client.post(SCAN_URL, json=SCAN, headers=auth_headers),
        ctx.client.post(SCAN_URL, json=SCAN, headers=auth_headers),
    )
    snapshot = await _db_snapshot(ctx)
    statuses = sorted(response.status_code for response in responses)
    evidence = (
        f"status={statuses} · "
        f"cuerpos={[response.text[:300] for response in responses]} · base={snapshot}"
    )

    assert len(snapshot["packages"]) == 1, evidence
    assert len(snapshot["receptions"]) == 1, evidence
    assert statuses == [201, 409], evidence

    created = next(response for response in responses if response.status_code == 201)
    rejected = next(response for response in responses if response.status_code == 409)
    assert rejected.headers["content-type"].startswith("application/problem+json")
    problem = rejected.json()
    assert problem["code"] == "duplicate_package", evidence
    assert problem["requires_confirmation"] is True, evidence
    assert problem["previous_reception"]["id"] == created.json()["id"], evidence
    assert rejected.headers["X-Correlation-Id"], evidence
    assert created.headers["X-Correlation-Id"], evidence


async def test_forced_interleaving_still_yields_one_reception(ctx, monkeypatch) -> None:
    """Fuerza que ambos escaneos lean 'paquete inexistente' antes de escribir.

    Sin la barrera, `asyncio.gather` podria serializarse por casualidad y el
    test no ejercitaria la carrera. El espia es solo de test: no cambia la
    logica de produccion, solo sincroniza la primera lectura.
    """

    barrier = asyncio.Barrier(2)
    real_get = PackageRepository.get_by_tracking_or_ml
    arrived: set[int] = set()

    async def synchronized_get(self, code):
        result = await real_get(self, code)
        key = id(asyncio.current_task())
        if key not in arrived:
            arrived.add(key)
            await asyncio.wait_for(barrier.wait(), timeout=5)
        return result

    monkeypatch.setattr(PackageRepository, "get_by_tracking_or_ml", synchronized_get)

    results = await asyncio.gather(
        _scan_with_own_uow(ctx, "operador-A"),
        _scan_with_own_uow(ctx, "operador-B"),
    )
    snapshot = await _db_snapshot(ctx)
    evidence = f"resultados={results} · base={snapshot}"

    assert len(arrived) == 2, f"la carrera no se sincronizo: {evidence}"
    created = [item for item in results if item["kind"] == "created"]
    duplicates = [item for item in results if item["kind"] == "duplicate"]
    assert len(created) == 1, evidence
    assert len(duplicates) == 1, evidence
    assert duplicates[0]["code"] == "duplicate_package", evidence
    assert duplicates[0]["status"] == 409, evidence
    assert duplicates[0]["previous_reception"]["id"] == created[0]["reception_id"], evidence
    assert len(snapshot["packages"]) == 1, evidence
    assert len(snapshot["receptions"]) == 1, evidence


async def test_simultaneous_scans_keep_counts_consistent(ctx) -> None:
    await asyncio.gather(
        _scan_with_own_uow(ctx, "operador-A"),
        _scan_with_own_uow(ctx, "operador-B"),
    )

    counts = await ctx.counts()
    async with ctx.factory() as session:
        unconfirmed = await session.scalar(
            select(func.count())
            .select_from(Reception)
            .where(Reception.duplicate_confirmed.is_(False))
        )
        confirmed = await session.scalar(
            select(func.count())
            .select_from(Reception)
            .where(Reception.duplicate_confirmed.is_(True))
        )

    evidence = f"counts={counts} · unconfirmed={unconfirmed} · confirmed={confirmed}"
    assert counts["packages"] == 1, evidence
    assert counts["receptions"] == 1, evidence
    assert unconfirmed == 1, evidence
    assert confirmed == 0, evidence
