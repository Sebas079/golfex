"""RF-012 (T-015): QR invalido se rechaza con motivo y sin escribir nada.

Un codigo escaneado que no es un paquete valido debe devolver 4xx descriptivo
(problem+json) y dejar la base intacta: ni paquetes ni ingresos nuevos.
"""

from __future__ import annotations

import pytest

SCAN_URL = "/api/v1/receptions/scan"
PACKAGES_URL = "/api/v1/packages"

VALID_ID = "4212345678"
SECRET_HASH = "hash-que-no-debe-filtrarse-9f3a"
SECRET_DIGIT = "987654"


@pytest.mark.parametrize(
    ("payload", "expected_code"),
    [
        pytest.param({}, "validation_error", id="sin-id"),
        pytest.param({"sender_id": "ML-SENDER-99887"}, "validation_error", id="id-ausente"),
        pytest.param({"id": ""}, "validation_error", id="id-vacio"),
        pytest.param({"id": "   "}, "validation_error", id="id-solo-espacios"),
        pytest.param({"id": 4212345678}, "validation_error", id="id-numero"),
        pytest.param({"id": ["4212345678"]}, "validation_error", id="id-lista"),
        pytest.param({"id": {"valor": "4212345678"}}, "validation_error", id="id-objeto"),
        pytest.param({"id": None}, "validation_error", id="id-null"),
        pytest.param(
            {"id": VALID_ID, "sender_id": 99887}, "validation_error", id="sender-id-numero"
        ),
        pytest.param(
            {"id": VALID_ID, "sender_id": ["ML"]}, "validation_error", id="sender-id-lista"
        ),
        pytest.param(
            {"id": VALID_ID, "hash_code": {"x": 1}},
            "validation_error",
            id="hash-code-objeto",
        ),
        pytest.param(
            {"id": VALID_ID, "security_digit": ["04"]},
            "validation_error",
            id="security-digit-lista",
        ),
        pytest.param(
            {"id": VALID_ID, "confirm_duplicate": "maybe"},
            "validation_error",
            id="confirm-duplicate-invalido",
        ),
        pytest.param({"id": "###"}, "invalid_qr", id="id-sin-alfanumericos"),
        pytest.param({"id": "-----"}, "invalid_qr", id="id-solo-simbolos"),
        pytest.param(
            {"id": "4212\u0000345", "hash_code": SECRET_HASH},
            "invalid_qr",
            id="id-con-caracter-de-control",
        ),
        pytest.param(
            {"id": VALID_ID, "sender_id": "ML\u007f", "security_digit": SECRET_DIGIT},
            "invalid_qr",
            id="sender-id-con-control",
        ),
        pytest.param(
            {"id": VALID_ID, "hash_code": "a\u0000b"},
            "invalid_qr",
            id="hash-code-con-control",
        ),
    ],
)
async def test_invalid_qr_payload_is_rejected_without_writing(
    ctx, auth_headers, payload: dict[str, object], expected_code: str
) -> None:
    before = await ctx.counts()

    response = await ctx.client.post(SCAN_URL, json=payload, headers=auth_headers)

    assert 400 <= response.status_code < 500, response.text
    assert response.headers["content-type"].startswith("application/problem+json")
    body = response.json()
    assert body["code"] == expected_code
    assert body["status"] == response.status_code
    assert body["detail"]
    assert body["title"]
    assert body["correlation_id"]
    assert "traceback" not in response.text.lower()
    assert f'"{SECRET_HASH}"' not in response.text
    assert f'"{SECRET_DIGIT}"' not in response.text

    after = await ctx.counts()
    assert after == before, f"el QR invalido escribio en la base: {after}"
    assert after == {"packages": 0, "receptions": 0, "clients": 0}

    listing = await ctx.client.get(PACKAGES_URL, headers=auth_headers)
    assert listing.status_code == 200
    assert listing.json()["total"] == 0


@pytest.mark.parametrize(
    ("raw_body", "label"),
    [
        pytest.param("{", "json-roto-llave-abierta"),
        pytest.param('{"id": "4212345678",}', "json-roto-coma-final"),
        pytest.param("no es json", "texto-plano"),
        pytest.param("[]", "json-array"),
        pytest.param('"4212345678"', "json-string"),
        pytest.param("null", "json-null"),
        pytest.param("", "cuerpo-vacio"),
    ],
)
async def test_malformed_body_is_rejected_without_writing(
    ctx, auth_headers, raw_body: str, label: str
) -> None:
    before = await ctx.counts()

    response = await ctx.client.post(
        SCAN_URL,
        content=raw_body.encode("utf-8"),
        headers={**auth_headers, "content-type": "application/json"},
    )

    assert 400 <= response.status_code < 500, f"{label}: {response.text}"
    assert response.headers["content-type"].startswith("application/problem+json")
    body = response.json()
    assert body["code"] == "validation_error"
    assert body["detail"]
    assert body["errors"], f"{label}: sin detalle de campo"
    for error in body["errors"]:
        assert error["message"], f"{label}: error sin motivo"
    # QA-001 (bajo): con JSON malformado FastAPI reporta loc ("body", <indice>)
    # y el handler lo serializa como field numerico (p. ej. "19"); el rechazo
    # 4xx y el motivo ("JSON decode error") igual se informan. Se acepta "body"
    # o el indice mientras se decide el contrato.
    field = body["errors"][0]["field"]
    assert field == "body" or field.isdigit(), body["errors"]
    assert body["correlation_id"]
    assert "traceback" not in response.text.lower()

    after = await ctx.counts()
    assert after == before, f"{label}: el cuerpo invalido escribio en la base"
    assert after == {"packages": 0, "receptions": 0, "clients": 0}


async def test_rejected_qr_does_not_block_a_later_valid_scan(ctx, auth_headers) -> None:
    invalid = await ctx.client.post(SCAN_URL, json={"id": "###"}, headers=auth_headers)
    assert invalid.status_code == 422

    valid = await ctx.client.post(
        SCAN_URL, json={"id": VALID_ID, "sender_id": "ML-SENDER-99887"}, headers=auth_headers
    )

    assert valid.status_code == 201
    assert (await ctx.counts())["packages"] == 1
    assert (await ctx.counts())["receptions"] == 1
