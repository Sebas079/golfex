"""RBAC: matriz por rol, denegacion por defecto y aplicacion inmediata (T-007)."""

from __future__ import annotations

import uuid

import pytest
from auth_helpers import db_events, set_user_fields
from conftest import (
    TEST_PASSWORD,
    bearer_headers,
    create_client,
    create_user,
)
from sqlalchemy import func, select

from app.db.models import Client, Package, Reception

PASSWORD = TEST_PASSWORD
NEW_PASSWORD = "NuevaClave123!"

MANUAL_PAYLOAD = {
    "tracking_code": "GF-RBAC-0001",
    "client_name": "Distribuidora Sur",
    "client_external_id": "EXT-RBAC-4471",
    "recipient_name": "Maria Lopez",
    "address": "Av. Rivadavia 1234, CABA",
    "phone": "+5491122334455",
    "weight_grams": 2500,
    "length_cm": 40.5,
    "width_cm": 30.0,
    "height_cm": 15.0,
    "description": "Caja de carton",
}


def _scan_payload(index: int) -> dict[str, str]:
    return {
        "id": f"42123000{index:02d}",
        "sender_id": "SENDER-RBAC-1",
        "hash_code": f"HASH-RBAC-{index}",
        "security_digit": "7",
    }


async def _counts(ctx) -> tuple[int, int, int]:
    async with ctx.factory() as session:
        packages = await session.scalar(select(func.count()).select_from(Package)) or 0
        receptions = (
            await session.scalar(select(func.count()).select_from(Reception)) or 0
        )
        clients = await session.scalar(select(func.count()).select_from(Client)) or 0
    return packages, receptions, clients


@pytest.mark.parametrize("role", ["operador", "supervisor"])
async def test_operador_and_supervisor_access_deposit_capabilities(
    ctx, role: str
) -> None:
    user = await create_user(
        ctx.factory,
        username=f"deposito-{role}",
        display_name=f"Deposito {role.title()}",
        role=role,
        password=PASSWORD,
    )
    headers = await bearer_headers(ctx, user)

    packages = await ctx.client.get("/api/v1/packages", headers=headers)
    clients = await ctx.client.get("/api/v1/clients", headers=headers)
    scan = await ctx.client.post(
        "/api/v1/receptions/scan",
        json=_scan_payload(1 if role == "operador" else 2),
        headers=headers,
    )
    manual = await ctx.client.post(
        "/api/v1/receptions/manual",
        json={**MANUAL_PAYLOAD, "tracking_code": f"GF-RBAC-{role}"},
        headers=headers,
    )

    assert packages.status_code == 200
    assert clients.status_code == 200
    assert scan.status_code == 201
    assert manual.status_code == 201
    assert await db_events(ctx, user_id=user.id, action="permission_denied") == []


def _denied_requests(package_id: uuid.UUID, client_id: uuid.UUID) -> list[dict]:
    return [
        {"method": "GET", "path": "/api/v1/packages"},
        {"method": "GET", "path": f"/api/v1/packages/{package_id}"},
        {"method": "GET", "path": "/api/v1/clients"},
        {
            "method": "POST",
            "path": "/api/v1/receptions/scan",
            "json": _scan_payload(90),
        },
        {
            "method": "POST",
            "path": "/api/v1/receptions/manual",
            "json": MANUAL_PAYLOAD,
        },
        {
            "method": "POST",
            "path": f"/api/v1/packages/{package_id}/associate-client",
            "json": {"client_id": str(client_id)},
        },
    ]


@pytest.mark.parametrize("role", ["admin", "repartidor"])
async def test_admin_and_repartidor_are_denied_deposit_and_modify_nothing(
    ctx, role: str
) -> None:
    user = await create_user(
        ctx.factory,
        username=f"sin-deposito-{role}",
        display_name=f"Sin Deposito {role.title()}",
        role=role,
        password=PASSWORD,
    )
    headers = await bearer_headers(ctx, user)
    client = await create_client(
        ctx.factory, name="Cliente RBAC", external_id=f"EXT-{role}"
    )
    before = await _counts(ctx)

    for request in _denied_requests(uuid.uuid4(), client.id):
        method = request["method"]
        response = await ctx.client.request(
            method,
            request["path"],
            json=request.get("json"),
            headers=headers,
        )
        assert response.status_code == 403, (method, request["path"], response.text)
        body = response.json()
        assert body["code"] == "forbidden"
        assert body["title"] == "Acceso denegado"
        assert (
            body["detail"]
            == "El usuario no tiene permiso para realizar esta operación."
        )
        assert response.headers["content-type"].startswith("application/problem+json")

    assert await _counts(ctx) == before
    denials = await db_events(ctx, user_id=user.id, action="permission_denied")
    assert len(denials) == len(_denied_requests(uuid.uuid4(), client.id))
    assert all(event.result == "rejected" for event in denials)
    assert {event.user_id for event in denials} == {user.id}


async def test_role_change_applies_on_next_request(ctx) -> None:
    user = await create_user(
        ctx.factory,
        username="cambia-rol",
        display_name="Cambia Rol",
        role="operador",
        password=PASSWORD,
    )
    headers = await bearer_headers(ctx, user)
    assert (
        await ctx.client.get("/api/v1/packages", headers=headers)
    ).status_code == 200

    await set_user_fields(ctx, user.id, role="admin")
    denied = await ctx.client.get("/api/v1/packages", headers=headers)
    assert denied.status_code == 403
    assert denied.json()["code"] == "forbidden"
    assert len(await db_events(ctx, user_id=user.id, action="permission_denied")) == 1

    await set_user_fields(ctx, user.id, role="supervisor")
    allowed = await ctx.client.get("/api/v1/packages", headers=headers)
    assert allowed.status_code == 200

    await set_user_fields(ctx, user.id, role="repartidor")
    denied_again = await ctx.client.get("/api/v1/packages", headers=headers)
    assert denied_again.status_code == 403
    assert len(await db_events(ctx, user_id=user.id, action="permission_denied")) == 2
    assert user.id is not None


@pytest.mark.parametrize("role", ["operador", "supervisor", "repartidor", "admin"])
async def test_all_roles_can_manage_own_session_and_password(ctx, role: str) -> None:
    user = await create_user(
        ctx.factory,
        username=f"propia-{role}",
        display_name=f"Cuenta Propia {role.title()}",
        role=role,
        password=PASSWORD,
    )

    login = await ctx.client.post(
        "/api/v1/auth/android/login",
        json={"username": f"propia-{role}", "password": PASSWORD},
    )
    assert login.status_code == 200
    access = login.json()["access_token"]
    refresh = login.json()["refresh_token"]

    refreshed = await ctx.client.post(
        "/api/v1/auth/android/refresh", json={"refresh_token": refresh}
    )
    assert refreshed.status_code == 200
    new_access = refreshed.json()["access_token"]

    changed = await ctx.client.put(
        "/api/v1/auth/password",
        json={"current_password": PASSWORD, "new_password": NEW_PASSWORD},
        headers={"Authorization": f"Bearer {new_access}"},
    )
    assert changed.status_code == 204
    revoked = await ctx.client.get(
        "/api/v1/packages", headers={"Authorization": f"Bearer {access}"}
    )
    assert revoked.status_code == 401

    relogin = await ctx.client.post(
        "/api/v1/auth/android/login",
        json={"username": f"propia-{role}", "password": NEW_PASSWORD},
    )
    assert relogin.status_code == 200
    logout = await ctx.client.post(
        "/api/v1/auth/logout",
        headers={"Authorization": f"Bearer {relogin.json()['access_token']}"},
    )
    assert logout.status_code == 204
    assert user.id is not None
