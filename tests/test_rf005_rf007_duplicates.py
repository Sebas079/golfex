"""RF-005 (advertencia) y RF-007 (rechazo): duplicado sin confirmar no escribe.

Un escaneo repetido sin `confirm_duplicate` debe devolver 409 con el ingreso
previo y dejar la base exactamente igual. Rechazar el duplicado (no confirmar)
no modifica el registro existente.
"""

from __future__ import annotations

import uuid

from app.db.models import Package
from sqlalchemy import select

SCAN_URL = "/api/v1/receptions/scan"
SCAN = {
    "id": "4212345678",
    "sender_id": "ML-SENDER-99887",
    "hash_code": "hash-original-111",
    "security_digit": "0421",
}


async def test_unconfirmed_duplicate_returns_409_with_previous_reception(ctx, auth_headers) -> None:
    first = await ctx.client.post(SCAN_URL, json=SCAN, headers=auth_headers)
    assert first.status_code == 201
    first_body = first.json()
    before = await ctx.counts()

    warning = await ctx.client.post(SCAN_URL, json=SCAN, headers=auth_headers)

    assert warning.status_code == 409
    assert warning.headers["content-type"].startswith("application/problem+json")
    body = warning.json()
    assert body["code"] == "duplicate_package"
    assert body["title"] == "El paquete ya fue ingresado"
    assert body["requires_confirmation"] is True
    assert body["status"] == 409
    assert body["correlation_id"]
    previous = body["previous_reception"]
    assert previous["id"] == first_body["id"]
    assert previous["source"] == "qr"
    assert previous["occurred_at"].endswith("Z")
    assert previous["created_at"].endswith("Z")
    assert previous["duplicate_confirmed"] is False
    assert previous["previous_reception_id"] is None
    assert previous["registered_by"]["display_name"] == "Operadora QA Deposito"
    assert body["detail"].endswith(".")
    assert "4212345678" in body["detail"]

    after = await ctx.counts()
    assert after == before
    assert after == {"packages": 1, "receptions": 1, "clients": 0}


async def test_rejecting_duplicate_does_not_modify_existing_record(
    ctx, auth_headers, client_factory
) -> None:
    """RF-007: rechazar (no confirmar) deja el paquete y su historial intactos."""

    await client_factory(name="Mercado Libre", external_id="ML-SENDER-99887")
    first = await ctx.client.post(SCAN_URL, json=SCAN, headers=auth_headers)
    assert first.status_code == 201
    package_id = uuid.UUID(first.json()["package"]["id"])

    async with ctx.factory() as session:
        original = await session.scalar(select(Package).where(Package.id == package_id))
        assert original is not None
        original_hash = original.hash_code
        original_digit = original.security_digit
        original_client_id = original.client_id
        original_updated_at = original.updated_at
    before = await ctx.counts()

    # El operador rechaza: reintenta sin confirmar, incluso con datos distintos.
    for _ in range(2):
        rejected = await ctx.client.post(
            SCAN_URL,
            json={**SCAN, "hash_code": "hash-nuevo-222", "security_digit": "9999"},
            headers=auth_headers,
        )
        assert rejected.status_code == 409
        assert rejected.json()["code"] == "duplicate_package"
        assert rejected.json()["requires_confirmation"] is True

    after = await ctx.counts()
    assert after == before

    async with ctx.factory() as session:
        stored = await session.scalar(select(Package).where(Package.id == package_id))
        assert stored is not None
        assert stored.hash_code == original_hash == SCAN["hash_code"]
        assert stored.security_digit == original_digit == SCAN["security_digit"]
        assert stored.client_id == original_client_id
        assert stored.updated_at == original_updated_at

    history = await ctx.receptions_for_tracking(SCAN["id"])
    assert len(history) == 1
    assert str(history[0].id) == first.json()["id"]
    assert history[0].duplicate_confirmed is False
    assert history[0].previous_reception_id is None

    detail = await ctx.client.get(f"/api/v1/packages/{package_id}", headers=auth_headers)
    assert detail.status_code == 200
    receptions = detail.json()["receptions"]
    assert len(receptions) == 1
    assert receptions[0]["id"] == first.json()["id"]
    assert detail.json()["client"]["name"] == "Mercado Libre"


async def test_warning_identifies_latest_reception_after_history_grows(ctx, auth_headers) -> None:
    first = await ctx.client.post(SCAN_URL, json=SCAN, headers=auth_headers)
    confirmed = await ctx.client.post(
        SCAN_URL, json={**SCAN, "confirm_duplicate": True}, headers=auth_headers
    )
    assert confirmed.status_code == 200
    before = await ctx.counts()

    warning = await ctx.client.post(SCAN_URL, json=SCAN, headers=auth_headers)

    assert warning.status_code == 409
    body = warning.json()
    assert body["previous_reception"]["id"] == confirmed.json()["id"]
    assert body["previous_reception"]["id"] != first.json()["id"]
    assert body["previous_reception"]["duplicate_confirmed"] is True
    assert await ctx.counts() == before
