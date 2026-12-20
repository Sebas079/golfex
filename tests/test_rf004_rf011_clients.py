"""RF-004 y RF-011: clientes externos reutilizables y cliente generico EXTERNO.

- RF-004: un `sender_id` desconocido o ausente deja el paquete como externo,
  sin cliente asociado, asociable despues manualmente.
- RF-011: en carga manual, el cliente externo se reutiliza por su ID y, si no
  se provee ID, se usa el cliente generico `EXTERNO` (unico y reutilizable).
"""

from __future__ import annotations

from app.db.models import Client
from sqlalchemy import select

SCAN_URL = "/api/v1/receptions/scan"
MANUAL_URL = "/api/v1/receptions/manual"

MANUAL = {
    "tracking_code": "GF-2026-000123",
    "client_name": "Distribuidora Sur",
    "client_external_id": "EXT-4471",
    "recipient_name": "Maria Lopez",
    "address": "Av. Rivadavia 1234, CABA",
    "phone": "+5491122334455",
}


async def test_manual_reuses_external_client_by_external_id(ctx, auth_headers) -> None:
    first = await ctx.client.post(MANUAL_URL, json=MANUAL, headers=auth_headers)
    assert first.status_code == 201
    first_client = first.json()["client"]
    assert first_client["client_kind"] == "external"
    assert first_client["external_id"] == "EXT-4471"
    assert first_client["name"] == "Distribuidora Sur"
    assert first.json()["is_external"] is True

    second = await ctx.client.post(
        MANUAL_URL,
        json={
            **MANUAL,
            "tracking_code": "GF-2026-000124",
            "client_name": "Distribuidora Sur SRL",
        },
        headers=auth_headers,
    )

    assert second.status_code == 201
    assert second.json()["client"]["id"] == first_client["id"]
    assert second.json()["client"]["name"] == "Distribuidora Sur"
    counts = await ctx.counts()
    assert counts == {"packages": 2, "receptions": 2, "clients": 1}


async def test_two_external_ids_create_two_clients(ctx, auth_headers) -> None:
    first = await ctx.client.post(MANUAL_URL, json=MANUAL, headers=auth_headers)
    second = await ctx.client.post(
        MANUAL_URL,
        json={
            **MANUAL,
            "tracking_code": "GF-2026-000124",
            "client_name": "Punto Norte",
            "client_external_id": "EXT-9000",
        },
        headers=auth_headers,
    )

    assert first.status_code == second.status_code == 201
    assert first.json()["client"]["id"] != second.json()["client"]["id"]
    assert (await ctx.counts())["clients"] == 2


async def test_manual_without_client_id_uses_generic_externo(ctx, auth_headers) -> None:
    payload = {key: value for key, value in MANUAL.items() if key != "client_external_id"}

    response = await ctx.client.post(MANUAL_URL, json=payload, headers=auth_headers)

    assert response.status_code == 201
    body = response.json()
    client = body["client"]
    assert client["client_kind"] == "generic"
    assert client["name"] == "EXTERNO"
    assert client["external_id"] is None
    assert body["is_external"] is True
    assert (await ctx.counts())["clients"] == 1


async def test_generic_externo_is_singleton_across_manual_receptions(ctx, auth_headers) -> None:
    payload = {key: value for key, value in MANUAL.items() if key != "client_external_id"}

    first = await ctx.client.post(MANUAL_URL, json=payload, headers=auth_headers)
    second = await ctx.client.post(
        MANUAL_URL,
        json={**payload, "tracking_code": "GF-2026-000125", "client_name": "Otro nombre"},
        headers=auth_headers,
    )

    assert first.status_code == second.status_code == 201
    assert first.json()["client"]["id"] == second.json()["client"]["id"]
    assert second.json()["client"]["name"] == "EXTERNO"
    assert (await ctx.counts())["clients"] == 1
    async with ctx.factory() as session:
        generics = list(
            (await session.scalars(select(Client).where(Client.client_kind == "generic"))).all()
        )
    assert len(generics) == 1
    assert generics[0].external_id is None


async def test_generic_and_external_are_distinct_clients(ctx, auth_headers) -> None:
    without_id = {key: value for key, value in MANUAL.items() if key != "client_external_id"}
    generic = await ctx.client.post(MANUAL_URL, json=without_id, headers=auth_headers)
    external = await ctx.client.post(
        MANUAL_URL,
        json={**MANUAL, "tracking_code": "GF-2026-000126"},
        headers=auth_headers,
    )

    assert generic.status_code == external.status_code == 201
    assert generic.json()["client"]["client_kind"] == "generic"
    assert external.json()["client"]["client_kind"] == "external"
    assert generic.json()["client"]["id"] != external.json()["client"]["id"]
    assert (await ctx.counts())["clients"] == 2


async def test_scan_with_unknown_sender_is_external_without_client(
    ctx, auth_headers, client_factory
) -> None:
    await client_factory(name="Mercado Libre", external_id="ML-SENDER-99887")

    response = await ctx.client.post(
        SCAN_URL,
        json={"id": "4212345678", "sender_id": "SENDER-DESCONOCIDO"},
        headers=auth_headers,
    )

    assert response.status_code == 201
    body = response.json()
    assert body["is_external"] is True
    assert body["client"] is None
    assert body["package"]["client_id"] is None
    assert body["package"]["is_external"] is True
    # RF-004: no se inventan clientes a partir del QR.
    assert (await ctx.counts())["clients"] == 1


async def test_scan_without_sender_is_external(ctx, auth_headers) -> None:
    response = await ctx.client.post(SCAN_URL, json={"id": "4212345679"}, headers=auth_headers)

    assert response.status_code == 201
    body = response.json()
    assert body["is_external"] is True
    assert body["client"] is None
    assert (await ctx.counts())["clients"] == 0


async def test_client_search_by_name_and_external_id(ctx, auth_headers, client_factory) -> None:
    """RF-009: busqueda de cliente por nombre y por ID en la carga manual."""

    await client_factory(name="Distribuidora Sur", external_id="EXT-4471", client_kind="external")
    await client_factory(name="Mercado Libre", external_id="ML-SENDER-99887")

    by_name = await ctx.client.get(
        "/api/v1/clients", params={"search": "distribuidora"}, headers=auth_headers
    )
    assert by_name.status_code == 200
    name_body = by_name.json()
    assert name_body["total"] == 1
    assert name_body["items"][0]["name"] == "Distribuidora Sur"
    assert name_body["items"][0]["external_id"] == "EXT-4471"

    by_id = await ctx.client.get(
        "/api/v1/clients",
        params={"external_id": "ML-SENDER-99887"},
        headers=auth_headers,
    )
    assert by_id.status_code == 200
    id_body = by_id.json()
    assert id_body["total"] == 1
    assert id_body["items"][0]["name"] == "Mercado Libre"
    assert id_body["items"][0]["client_kind"] == "regular"

    empty = await ctx.client.get(
        "/api/v1/clients", params={"search": "inexistente"}, headers=auth_headers
    )
    assert empty.status_code == 200
    assert empty.json()["total"] == 0
    assert empty.json()["items"] == []


async def test_client_search_requires_authentication(ctx) -> None:
    response = await ctx.client.get("/api/v1/clients", params={"search": "sur"})

    assert response.status_code == 401
    assert response.json()["code"] == "unauthorized"


async def test_scan_with_known_sender_associates_regular_client(
    ctx, auth_headers, client_factory
) -> None:
    client = await client_factory(name="Mercado Libre", external_id="ML-SENDER-99887")

    response = await ctx.client.post(
        SCAN_URL,
        json={"id": "4212345678", "sender_id": "ML-SENDER-99887"},
        headers=auth_headers,
    )

    assert response.status_code == 201
    body = response.json()
    assert body["is_external"] is False
    assert body["client"]["id"] == str(client.id)
    assert body["package"]["client_id"] == str(client.id)
    assert body["package"]["is_external"] is False
    # RF-002: el identificador del paquete y el remitente salen del QR.
    assert body["package"]["ml_id"] == "4212345678"
    assert body["package"]["tracking_code"] == "4212345678"
