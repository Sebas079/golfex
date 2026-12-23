"""RF-006 y RF-013: duplicado confirmado crea un nuevo ingreso y audita.

Al confirmar, el sistema registra un ingreso nuevo, conserva el historial
anterior y guarda fecha/hora en UTC (sufijo Z) junto con el usuario.
"""

from __future__ import annotations

import re
from datetime import datetime

from app.db.models import Reception, User

SCAN_URL = "/api/v1/receptions/scan"
SCAN = {
    "id": "4212345678",
    "sender_id": "ML-SENDER-99887",
    "hash_code": "hash-original-111",
    "security_digit": "0421",
}

ISO_UTC = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z$")


async def test_confirmed_duplicate_creates_new_reception_and_keeps_history(
    ctx, auth_headers, client_factory
) -> None:
    client = await client_factory(name="Mercado Libre", external_id="ML-SENDER-99887")
    first = await ctx.client.post(SCAN_URL, json=SCAN, headers=auth_headers)
    assert first.status_code == 201
    first_body = first.json()

    second = await ctx.client.post(
        SCAN_URL,
        json={**SCAN, "hash_code": "hash-nuevo-222", "confirm_duplicate": True},
        headers=auth_headers,
    )

    assert second.status_code == 200
    second_body = second.json()
    assert second_body["duplicate_confirmed"] is True
    assert second_body["previous_reception_id"] == first_body["id"]
    assert second_body["id"] != first_body["id"]
    assert second_body["package"]["id"] == first_body["package"]["id"]
    assert second_body["client"]["id"] == str(client.id)
    assert second_body["source"] == "qr"
    assert second_body["registered_by"]["display_name"] == "Operadora QA Deposito"
    assert second.headers["location"] == first.headers["location"]

    counts = await ctx.counts()
    assert counts == {"packages": 1, "receptions": 2, "clients": 1}

    history = await ctx.receptions_for_tracking(SCAN["id"])
    assert [str(item.id) for item in history] == [first_body["id"], second_body["id"]]
    assert history[0].duplicate_confirmed is False
    assert history[0].previous_reception_id is None
    assert history[1].duplicate_confirmed is True
    assert str(history[1].previous_reception_id) == first_body["id"]


async def test_confirmed_duplicate_timestamps_are_utc_with_z_suffix(ctx, auth_headers) -> None:
    first = await ctx.client.post(SCAN_URL, json=SCAN, headers=auth_headers)
    assert first.status_code == 201

    second = await ctx.client.post(
        SCAN_URL, json={**SCAN, "confirm_duplicate": True}, headers=auth_headers
    )

    assert second.status_code == 200
    body = second.json()
    for field in ("occurred_at", "created_at"):
        assert ISO_UTC.match(body[field]), f"{field}={body[field]}"
        parsed = datetime.fromisoformat(body[field].replace("Z", "+00:00"))
        assert parsed.utcoffset() is not None
        assert parsed.utcoffset().total_seconds() == 0
    assert ISO_UTC.match(body["package"]["created_at"])

    detail = await ctx.client.get(f"/api/v1/packages/{body['package']['id']}", headers=auth_headers)
    assert detail.status_code == 200
    for reception in detail.json()["receptions"]:
        assert ISO_UTC.match(reception["occurred_at"]), reception["occurred_at"]
        assert ISO_UTC.match(reception["created_at"]), reception["created_at"]

    history = await ctx.receptions_for_tracking(SCAN["id"])
    occurred = [item.occurred_at for item in history]
    assert occurred[0] is not None and occurred[1] is not None
    assert occurred[1] >= occurred[0]


async def test_history_keeps_first_reception_unchanged_after_confirmation(
    ctx, auth_headers
) -> None:
    first = await ctx.client.post(SCAN_URL, json=SCAN, headers=auth_headers)
    first_package = first.json()["package"]["id"]
    detail_before = await ctx.client.get(f"/api/v1/packages/{first_package}", headers=auth_headers)
    original_reception = detail_before.json()["receptions"][0]

    confirmed = await ctx.client.post(
        SCAN_URL, json={**SCAN, "confirm_duplicate": True}, headers=auth_headers
    )
    assert confirmed.status_code == 200

    detail_after = await ctx.client.get(f"/api/v1/packages/{first_package}", headers=auth_headers)
    receptions = detail_after.json()["receptions"]
    assert len(receptions) == 2
    assert receptions[0] == original_reception
    assert receptions[1]["duplicate_confirmed"] is True
    assert receptions[1]["previous_reception_id"] == original_reception["id"]


async def test_each_reception_records_operator_and_occurred_at(ctx, auth_headers) -> None:
    """RF-013: fecha, hora y usuario en cada ingreso, incluido el confirmado."""

    first = await ctx.client.post(SCAN_URL, json=SCAN, headers=auth_headers)
    second = await ctx.client.post(
        SCAN_URL, json={**SCAN, "confirm_duplicate": True}, headers=auth_headers
    )
    assert first.status_code == 201
    assert second.status_code == 200

    history = await ctx.receptions_for_tracking(SCAN["id"])
    assert len(history) == 2
    operator_id = ctx.operator.id

    async with ctx.factory() as session:
        operator = await session.get(User, operator_id)
        assert operator is not None

    for reception in history:
        assert isinstance(reception, Reception)
        assert reception.user_id == operator_id
        assert reception.occurred_at is not None
        assert reception.source == "qr"

    expected_user = {
        "id": str(ctx.operator.id),
        "display_name": "Operadora QA Deposito",
    }
    assert first.json()["registered_by"] == expected_user
    assert second.json()["registered_by"] == expected_user

    detail = await ctx.client.get(
        f"/api/v1/packages/{first.json()['package']['id']}", headers=auth_headers
    )
    for reception in detail.json()["receptions"]:
        assert reception["registered_by"] == expected_user
        assert ISO_UTC.match(reception["occurred_at"])


async def test_confirming_without_previous_duplicate_is_plain_creation(ctx, auth_headers) -> None:
    """`confirm_duplicate=true` en un paquete nuevo no inventa un historial."""

    response = await ctx.client.post(
        SCAN_URL, json={**SCAN, "confirm_duplicate": True}, headers=auth_headers
    )

    assert response.status_code == 201
    body = response.json()
    assert body["duplicate_confirmed"] is False
    assert body["previous_reception_id"] is None
    assert (await ctx.counts())["receptions"] == 1
