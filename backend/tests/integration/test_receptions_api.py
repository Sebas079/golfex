"""T-014: flujo HTTP de escaneo y carga manual (RF-001 a RF-015)."""

from __future__ import annotations

import re

SCAN = {
    "id": "4212345678",
    "sender_id": "ML-SENDER-99887",
    "hash_code": "a3f1c9d2e5b7",
    "security_digit": "0421",
}

MANUAL = {
    "tracking_code": "GF-2026-000123",
    "client_name": "Distribuidora Sur",
    "client_external_id": "EXT-4471",
    "recipient_name": "Maria Lopez",
    "address": "Av. Rivadavia 1234, CABA",
    "phone": "+5491122334455",
    "weight_grams": 2500,
    "length_cm": 40.5,
    "width_cm": 30.0,
    "height_cm": 15.0,
    "description": "Caja de carton, fragil",
}


async def test_scan_returns_package_and_client(
    ctx, auth_headers, client_factory
) -> None:
    client = await client_factory()

    response = await ctx.client.post(
        "/api/v1/receptions/scan", json=SCAN, headers=auth_headers
    )

    assert response.status_code == 201
    body = response.json()
    assert body["package"]["tracking_code"] == "4212345678"
    assert body["package"]["ml_id"] == "4212345678"
    assert body["package"]["is_external"] is False
    assert body["client"]["id"] == str(client.id)
    assert body["source"] == "qr"
    assert body["duplicate_confirmed"] is False
    assert body["registered_by"]["display_name"] == "Operador Deposito 01"
    assert response.headers["location"] == f"/api/v1/packages/{body['package']['id']}"


async def test_scan_timestamps_are_utc(ctx, auth_headers) -> None:
    """RF-006: SQLite devuelve naive; la API debe responder en UTC con offset."""

    response = await ctx.client.post(
        "/api/v1/receptions/scan", json=SCAN, headers=auth_headers
    )

    assert response.status_code == 201
    body = response.json()
    for field in ("occurred_at", "created_at"):
        assert body[field].endswith("Z"), body[field]
    assert body["package"]["created_at"].endswith("Z")


async def test_duplicate_message_uses_utc_iso_timestamp(ctx, auth_headers) -> None:
    await ctx.client.post("/api/v1/receptions/scan", json=SCAN, headers=auth_headers)

    duplicate = await ctx.client.post(
        "/api/v1/receptions/scan", json=SCAN, headers=auth_headers
    )

    assert duplicate.status_code == 409
    detail = duplicate.json()["detail"]
    match = re.search(
        r"(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:Z|[+-]\d{2}:\d{2}))", detail
    )
    assert match is not None, detail
    assert "." not in match.group(1)


async def test_scan_with_unknown_sender_is_external(ctx, auth_headers) -> None:
    response = await ctx.client.post(
        "/api/v1/receptions/scan",
        json={"id": "4212345679"},
        headers=auth_headers,
    )

    assert response.status_code == 201
    body = response.json()
    assert body["is_external"] is True
    assert body["client"] is None
    assert body["package"]["client_id"] is None


async def test_duplicate_requires_confirmation_and_keeps_history(
    ctx, auth_headers
) -> None:
    first = await ctx.client.post(
        "/api/v1/receptions/scan", json=SCAN, headers=auth_headers
    )
    assert first.status_code == 201

    duplicate = await ctx.client.post(
        "/api/v1/receptions/scan", json=SCAN, headers=auth_headers
    )

    assert duplicate.status_code == 409
    assert duplicate.headers["content-type"].startswith("application/problem+json")
    body = duplicate.json()
    assert body["code"] == "duplicate_package"
    assert body["requires_confirmation"] is True
    assert body["previous_reception"]["id"] == first.json()["id"]

    confirmed = await ctx.client.post(
        "/api/v1/receptions/scan",
        json={**SCAN, "confirm_duplicate": True},
        headers=auth_headers,
    )

    assert confirmed.status_code == 200
    confirmed_body = confirmed.json()
    assert confirmed_body["duplicate_confirmed"] is True
    assert confirmed_body["previous_reception_id"] == first.json()["id"]

    detail = await ctx.client.get(
        f"/api/v1/packages/{confirmed_body['package']['id']}", headers=auth_headers
    )
    history = detail.json()["receptions"]
    assert len(history) == 2
    assert history[0]["id"] == first.json()["id"]
    assert history[1]["duplicate_confirmed"] is True


async def test_invalid_qr_returns_422_without_writing(ctx, auth_headers) -> None:
    response = await ctx.client.post(
        "/api/v1/receptions/scan", json={"id": "###"}, headers=auth_headers
    )

    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "invalid_qr"
    assert body["correlation_id"]

    listing = await ctx.client.get("/api/v1/packages", headers=auth_headers)
    assert listing.json()["total"] == 0


async def test_missing_body_field_returns_validation_error(ctx, auth_headers) -> None:
    response = await ctx.client.post(
        "/api/v1/receptions/scan", json={}, headers=auth_headers
    )

    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "validation_error"
    assert body["errors"][0]["field"] == "id"


async def test_scan_requires_authentication(ctx) -> None:
    response = await ctx.client.post("/api/v1/receptions/scan", json=SCAN)

    assert response.status_code == 401
    assert response.json()["code"] == "unauthorized"


async def test_invalid_token_is_rejected(ctx) -> None:
    response = await ctx.client.post(
        "/api/v1/receptions/scan",
        json=SCAN,
        headers={"Authorization": "Bearer no-es-un-jwt"},
    )

    assert response.status_code == 401


async def test_inactive_user_is_unauthorized(ctx, inactive_headers) -> None:
    response = await ctx.client.post(
        "/api/v1/receptions/scan", json=SCAN, headers=inactive_headers
    )

    assert response.status_code == 401
    assert response.json()["code"] == "unauthorized"


async def test_correlation_id_is_echoed(ctx, auth_headers) -> None:
    response = await ctx.client.post(
        "/api/v1/receptions/scan",
        json=SCAN,
        headers={**auth_headers, "X-Correlation-Id": "cid-123"},
    )

    assert response.headers["X-Correlation-Id"] == "cid-123"
    assert response.headers["X-Content-Type-Options"] == "nosniff"


async def test_manual_creates_and_reuses_external_client(ctx, auth_headers) -> None:
    first = await ctx.client.post(
        "/api/v1/receptions/manual", json=MANUAL, headers=auth_headers
    )

    assert first.status_code == 201
    body = first.json()
    assert body["source"] == "manual"
    assert body["package"]["ml_id"] is None
    assert body["client"]["client_kind"] == "external"
    assert body["client"]["external_id"] == "EXT-4471"
    assert body["is_external"] is True

    second = await ctx.client.post(
        "/api/v1/receptions/manual",
        json={**MANUAL, "tracking_code": "GF-2026-000124"},
        headers=auth_headers,
    )

    assert second.status_code == 201
    assert second.json()["client"]["id"] == body["client"]["id"]


async def test_manual_without_client_id_uses_generic(ctx, auth_headers) -> None:
    payload = {
        key: value for key, value in MANUAL.items() if key != "client_external_id"
    }

    response = await ctx.client.post(
        "/api/v1/receptions/manual", json=payload, headers=auth_headers
    )

    assert response.status_code == 201
    body = response.json()
    assert body["client"]["client_kind"] == "generic"
    assert body["client"]["name"] == "EXTERNO"
    assert body["client"]["external_id"] is None


async def test_manual_missing_required_field_is_rejected(ctx, auth_headers) -> None:
    payload = {key: value for key, value in MANUAL.items() if key != "phone"}

    response = await ctx.client.post(
        "/api/v1/receptions/manual", json=payload, headers=auth_headers
    )

    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "validation_error"
    assert body["errors"][0]["field"] == "phone"


async def test_manual_duplicate_tracking_code_is_conflict(ctx, auth_headers) -> None:
    await ctx.client.post(
        "/api/v1/receptions/manual", json=MANUAL, headers=auth_headers
    )

    response = await ctx.client.post(
        "/api/v1/receptions/manual", json=MANUAL, headers=auth_headers
    )

    assert response.status_code == 409
    assert response.json()["code"] == "duplicate_tracking_code"
