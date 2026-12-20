"""T-013: ramas de fallback por `IntegrityError` en `services/clients.py`.

Carrera: entre la lectura (`get_by_external_id` / `get_generic`) y el insert
del cliente, otro operador crea el mismo externo o el generico `EXTERNO`. El
indice unico parcial rechaza el insert y el servicio debe devolver el cliente
ganador (no 500 ni duplicados).

Determinismo: se simula la lectura obsoleta con un espia de test que devuelve
`None` en la primera lectura y delega en el repositorio real despues; la fila
competidora ya existe en la base antes del flush.
"""

from __future__ import annotations

from app.db.models import Client
from app.repositories.sqlalchemy import ClientRepository

MANUAL_URL = "/api/v1/receptions/manual"

MANUAL = {
    "tracking_code": "GF-2026-000123",
    "client_name": "Distribuidora Sur",
    "client_external_id": "EXT-4471",
    "recipient_name": "Maria Lopez",
    "address": "Av. Rivadavia 1234, CABA",
    "phone": "+5491122334455",
}


async def test_external_client_insert_race_falls_back_to_existing_client(
    ctx, auth_headers, client_factory, monkeypatch
) -> None:
    existing = await client_factory(
        name="Distribuidora Sur", external_id="EXT-4471", client_kind="external"
    )
    real_get = ClientRepository.get_by_external_id
    reads: list[str] = []

    async def stale_first_read(self, external_id):
        result = await real_get(self, external_id)
        reads.append(external_id)
        if external_id == "EXT-4471" and len(reads) == 1:
            return None
        return result

    monkeypatch.setattr(ClientRepository, "get_by_external_id", stale_first_read)

    response = await ctx.client.post(MANUAL_URL, json=MANUAL, headers=auth_headers)

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["client"]["id"] == str(existing.id)
    # El cliente ganador conserva su nombre; no se sobrescribe con el payload.
    assert body["client"]["name"] == "Distribuidora Sur"
    assert body["client"]["client_kind"] == "external"
    assert body["client"]["external_id"] == "EXT-4471"
    assert body["is_external"] is True
    assert body["source"] == "manual"
    assert reads == ["EXT-4471", "EXT-4471"]

    counts = await ctx.counts()
    assert counts == {"packages": 1, "receptions": 1, "clients": 1}

    # La sesion queda usable: una segunda carga reutiliza el mismo cliente.
    again = await ctx.client.post(
        MANUAL_URL,
        json={**MANUAL, "tracking_code": "GF-2026-000124"},
        headers=auth_headers,
    )
    assert again.status_code == 201
    assert again.json()["client"]["id"] == str(existing.id)
    assert (await ctx.counts())["clients"] == 1


async def test_generic_client_insert_race_falls_back_to_existing_generic(
    ctx, auth_headers, monkeypatch
) -> None:
    async with ctx.factory() as session:
        existing = Client(client_kind="generic", name="EXTERNO", external_id=None)
        session.add(existing)
        await session.commit()
        await session.refresh(existing)
    existing_id = str(existing.id)

    real_get = ClientRepository.get_generic
    reads: list[bool] = []

    async def stale_first_read(self):
        result = await real_get(self)
        reads.append(True)
        if len(reads) == 1:
            return None
        return result

    monkeypatch.setattr(ClientRepository, "get_generic", stale_first_read)

    payload = {key: value for key, value in MANUAL.items() if key != "client_external_id"}
    response = await ctx.client.post(MANUAL_URL, json=payload, headers=auth_headers)

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["client"]["id"] == existing_id
    assert body["client"]["client_kind"] == "generic"
    assert body["client"]["name"] == "EXTERNO"
    assert body["client"]["external_id"] is None
    assert body["is_external"] is True
    assert len(reads) == 2

    counts = await ctx.counts()
    assert counts == {"packages": 1, "receptions": 1, "clients": 1}
