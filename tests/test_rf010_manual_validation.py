"""RF-010: la carga manual exige los campos obligatorios; el resto es opcional.

Obligatorios: codigo de seguimiento, nombre e ID de cliente (ID opcional por
RF-011), destinatario, direccion y telefono. Opcionales: peso, medidas y
descripcion. Un cuerpo incompleto devuelve 422 y no escribe nada.
"""

from __future__ import annotations

import pytest

MANUAL_URL = "/api/v1/receptions/manual"

REQUIRED = {
    "tracking_code": "GF-2026-000123",
    "client_name": "Distribuidora Sur",
    "recipient_name": "Maria Lopez",
    "address": "Av. Rivadavia 1234, CABA",
    "phone": "+5491122334455",
}


@pytest.mark.parametrize("missing_field", sorted(REQUIRED))
async def test_manual_missing_required_field_is_rejected_without_writing(
    ctx, auth_headers, missing_field: str
) -> None:
    payload = {key: value for key, value in REQUIRED.items() if key != missing_field}
    before = await ctx.counts()

    response = await ctx.client.post(MANUAL_URL, json=payload, headers=auth_headers)

    assert response.status_code == 422
    assert response.headers["content-type"].startswith("application/problem+json")
    body = response.json()
    assert body["code"] == "validation_error"
    assert body["detail"] == "El cuerpo de la peticion no es valido."
    fields = [error["field"] for error in body["errors"]]
    assert missing_field in fields, body["errors"]
    for error in body["errors"]:
        assert error["message"]
    assert await ctx.counts() == before == {"packages": 0, "receptions": 0, "clients": 0}


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("tracking_code", ""),
        ("tracking_code", "   "),
        ("client_name", "   "),
        ("recipient_name", ""),
        ("address", "  "),
        ("phone", ""),
        ("phone", "1" * 33),
        ("tracking_code", "x" * 65),
    ],
)
async def test_manual_blank_or_oversized_required_field_is_rejected(
    ctx, auth_headers, field: str, value: str
) -> None:
    payload = {**REQUIRED, field: value}

    response = await ctx.client.post(MANUAL_URL, json=payload, headers=auth_headers)

    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "validation_error"
    assert field in [error["field"] for error in body["errors"]]
    assert (await ctx.counts())["packages"] == 0


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("weight_grams", 0),
        ("weight_grams", -10),
        ("length_cm", 0),
        ("width_cm", -1),
        ("height_cm", "alta"),
    ],
)
async def test_manual_invalid_optional_field_is_rejected(
    ctx, auth_headers, field: str, value: object
) -> None:
    response = await ctx.client.post(
        MANUAL_URL, json={**REQUIRED, field: value}, headers=auth_headers
    )

    assert response.status_code == 422
    assert field in [error["field"] for error in response.json()["errors"]]
    assert (await ctx.counts())["packages"] == 0


async def test_manual_with_only_required_fields_succeeds(ctx, auth_headers) -> None:
    response = await ctx.client.post(MANUAL_URL, json=REQUIRED, headers=auth_headers)

    assert response.status_code == 201
    body = response.json()
    assert body["source"] == "manual"
    assert body["package"]["tracking_code"] == "GF-2026-000123"
    assert body["package"]["ml_id"] is None
    assert body["occurred_at"].endswith("Z")
    assert body["registered_by"]["display_name"] == "Operadora QA Deposito"
    assert body["duplicate_confirmed"] is False

    detail = await ctx.client.get(f"/api/v1/packages/{body['package']['id']}", headers=auth_headers)
    assert detail.status_code == 200
    package = detail.json()
    assert package["recipient_name"] == "Maria Lopez"
    assert package["address"] == "Av. Rivadavia 1234, CABA"
    assert package["phone"] == "+5491122334455"
    assert package["weight_grams"] is None
    assert package["length_cm"] is None
    assert package["width_cm"] is None
    assert package["height_cm"] is None
    assert package["description"] is None


async def test_manual_with_all_optional_fields_persists_them(ctx, auth_headers) -> None:
    payload = {
        **REQUIRED,
        "weight_grams": 2500,
        "length_cm": 40.5,
        "width_cm": 30,
        "height_cm": 15,
        "description": "Caja de carton, fragil",
    }

    response = await ctx.client.post(MANUAL_URL, json=payload, headers=auth_headers)

    assert response.status_code == 201
    package_id = response.json()["package"]["id"]
    detail = await ctx.client.get(f"/api/v1/packages/{package_id}", headers=auth_headers)
    package = detail.json()
    assert package["weight_grams"] == 2500
    assert package["length_cm"] == 40.5
    assert package["width_cm"] == 30.0
    assert package["height_cm"] == 15.0
    assert package["description"] == "Caja de carton, fragil"


async def test_manual_unknown_field_is_rejected(ctx, auth_headers) -> None:
    response = await ctx.client.post(
        MANUAL_URL,
        json={**REQUIRED, "campo_inexistente": "x"},
        headers=auth_headers,
    )

    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"
    assert (await ctx.counts())["packages"] == 0


async def test_manual_requires_authentication(ctx) -> None:
    response = await ctx.client.post(MANUAL_URL, json=REQUIRED)

    assert response.status_code == 401
    assert response.json()["code"] == "unauthorized"
    assert (await ctx.counts())["packages"] == 0
