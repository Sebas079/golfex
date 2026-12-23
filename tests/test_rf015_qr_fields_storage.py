"""RF-015: `hash_code` y `security_digit` se almacenan sin validarse.

La recepcion no valida esos campos contra Mercado Libre; solo los persiste
asociados al paquete para usarlos despues en la entrega (PoD).
"""

from __future__ import annotations

import uuid

from app.db.models import Package
from sqlalchemy import select

SCAN_URL = "/api/v1/receptions/scan"


async def test_qr_fields_are_stored_verbatim_without_validation(ctx, auth_headers) -> None:
    payload = {
        "id": "4212345678",
        "sender_id": "ML-SENDER-99887",
        "hash_code": "no-es-un-hash-valido-!!",
        "security_digit": "xx",
    }

    response = await ctx.client.post(SCAN_URL, json=payload, headers=auth_headers)

    assert response.status_code == 201
    body = response.json()
    assert body["package"]["ml_id"] == payload["id"]
    assert body["package"]["tracking_code"] == payload["id"]

    async with ctx.factory() as session:
        package = await session.scalar(
            select(Package).where(Package.id == uuid.UUID(body["package"]["id"]))
        )
    assert package is not None
    assert package.hash_code == payload["hash_code"]
    assert package.security_digit == payload["security_digit"]


async def test_qr_fields_are_optional(ctx, auth_headers) -> None:
    response = await ctx.client.post(SCAN_URL, json={"id": "4212345679"}, headers=auth_headers)

    assert response.status_code == 201
    body = response.json()
    async with ctx.factory() as session:
        package = await session.scalar(
            select(Package).where(Package.id == uuid.UUID(body["package"]["id"]))
        )
    assert package is not None
    assert package.hash_code is None
    assert package.security_digit is None
    assert package.status == "received"
    assert package.ml_id == "4212345679"


async def test_confirmed_duplicate_updates_stored_qr_fields(ctx, auth_headers) -> None:
    original = {
        "id": "4212345678",
        "sender_id": "ML-SENDER-99887",
        "hash_code": "hash-original-111",
        "security_digit": "0421",
    }
    first = await ctx.client.post(SCAN_URL, json=original, headers=auth_headers)
    assert first.status_code == 201

    second = await ctx.client.post(
        SCAN_URL,
        json={
            **original,
            "hash_code": "hash-nuevo-222",
            "security_digit": "9999",
            "confirm_duplicate": True,
        },
        headers=auth_headers,
    )

    assert second.status_code == 200
    async with ctx.factory() as session:
        package = await session.scalar(
            select(Package).where(Package.id == uuid.UUID(first.json()["package"]["id"]))
        )
    assert package is not None
    assert package.hash_code == "hash-nuevo-222"
    assert package.security_digit == "9999"
    assert (await ctx.counts())["receptions"] == 2
