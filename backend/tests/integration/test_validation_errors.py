"""T-021 (QA-001): `field` de errores de validacion ante JSON malformado."""

from __future__ import annotations

import pytest

SCAN_URL = "/api/v1/receptions/scan"
MANUAL_URL = "/api/v1/receptions/manual"


@pytest.mark.parametrize(
    "raw_body",
    [
        "no es json",
        "{",
        '{"id": "4212345678",}',
    ],
)
async def test_malformed_json_reports_body_as_field(ctx, auth_headers, raw_body: str) -> None:
    response = await ctx.client.post(
        SCAN_URL,
        content=raw_body.encode("utf-8"),
        headers={**auth_headers, "content-type": "application/json"},
    )

    assert response.status_code == 422
    assert response.headers["content-type"].startswith("application/problem+json")
    body = response.json()
    assert body["code"] == "validation_error"
    assert body["status"] == 422
    assert body["errors"][0]["field"] == "body"
    assert "traceback" not in response.text.lower()


async def test_invalid_body_field_keeps_its_name(ctx, auth_headers) -> None:
    payload = {
        "tracking_code": "GF-2026-000123",
        "client_name": "Distribuidora Sur",
        "recipient_name": "Maria Lopez",
        "address": "Av. Rivadavia 1234, CABA",
        "phone": "+5491122334455",
        "weight_grams": "no-es-un-numero",
    }

    response = await ctx.client.post(MANUAL_URL, json=payload, headers=auth_headers)

    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "validation_error"
    assert "weight_grams" in [error["field"] for error in body["errors"]]


async def test_missing_body_field_keeps_its_name(ctx, auth_headers) -> None:
    response = await ctx.client.post(SCAN_URL, json={}, headers=auth_headers)

    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "validation_error"
    assert body["errors"][0]["field"] == "id"
