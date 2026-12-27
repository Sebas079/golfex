"""Gestion de usuarios por `admin`, primer `admin` y reset (T-008..T-010).

Cubre RF-027, RF-032..RF-046, RF-047..RF-054 y RF-066..RF-068.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from auth_helpers import (
    db_events,
    db_sessions,
    db_tokens,
    parse_iso,
    set_user_fields,
)
from conftest import TEST_PASSWORD, bearer_headers, create_user
from sqlalchemy import func, select

from app.core.errors import (
    FirstAdminAlreadyExists,
    FirstAdminInitRejected,
    InvalidUserData,
    LastAdminProtection,
    PasswordPolicyViolation,
    PlatformAuthorizationRequired,
    UsernameConflict,
)
from app.core.security import verify_password
from app.db.models import Reception, SecurityEvent, User
from app.repositories.sqlalchemy import UnitOfWork
from app.services.users import (
    create_user as create_user_service,
)
from app.services.users import (
    deactivate_user,
    initialize_first_admin,
    update_user,
)

PASSWORD = TEST_PASSWORD
TEMP_PASSWORD = "Temporal123!"
NEW_PASSWORD = "NuevaClave456!"
ADMIN_USERNAME = "admin-user"
ADMIN_DISPLAY = "Admin User"

USER_READ_KEYS = {
    "id",
    "username",
    "display_name",
    "role",
    "is_active",
    "must_change_password",
    "is_locked",
    "locked_until",
    "created_at",
    "updated_at",
}
USER_PAGE_KEYS = {"items", "page", "page_size", "total"}

MANUAL_PAYLOAD = {
    "tracking_code": "GF-USERS-0001",
    "client_name": "Distribuidora Usuarios",
    "client_external_id": "EXT-USERS-4471",
    "recipient_name": "Maria Lopez",
    "address": "Av. Rivadavia 1234, CABA",
    "phone": "+5491122334455",
    "weight_grams": 2500,
    "length_cm": 40.5,
    "width_cm": 30.0,
    "height_cm": 15.0,
    "description": "Caja de carton",
}


async def _create_admin(ctx) -> User:
    return await create_user(
        ctx.factory,
        username=ADMIN_USERNAME,
        display_name=ADMIN_DISPLAY,
        role="admin",
        password=PASSWORD,
    )


async def _admin_headers(ctx) -> tuple[User, dict[str, str]]:
    admin = await _create_admin(ctx)
    return admin, await bearer_headers(ctx, admin)


async def _login_android(ctx, username: str, password: str = PASSWORD) -> dict[str, object]:
    response = await ctx.client.post(
        "/api/v1/auth/android/login",
        json={"username": username, "password": password},
    )
    assert response.status_code == 200, response.text
    return response.json()


async def _user_count(ctx) -> int:
    async with ctx.factory() as session:
        total = await session.scalar(select(func.count()).select_from(User))
    return int(total or 0)


async def _db_user_by_id(ctx, user_id: uuid.UUID) -> User:
    async with ctx.factory() as session:
        user = await session.get(User, user_id)
    assert user is not None
    return user


def _create_payload(
    username: str = "nuevo-operador",
    display_name: str = "Nuevo Operador",
    role: str = "operador",
    password: str = PASSWORD,
) -> dict[str, str]:
    return {
        "username": username,
        "display_name": display_name,
        "role": role,
        "initial_password": password,
    }


async def test_list_users_safe_fields_filters_and_pagination(ctx) -> None:
    admin, headers = await _admin_headers(ctx)
    operator = await create_user(
        ctx.factory,
        username="Buscar Operador",
        display_name="Operador Visible",
        role="operador",
        password=PASSWORD,
    )
    inactive = await create_user(
        ctx.factory,
        username="inactivo-user",
        display_name="Cuenta Inactiva Visible",
        role="supervisor",
        password=PASSWORD,
        is_active=False,
    )
    locked = await create_user(
        ctx.factory,
        username="bloqueado-user",
        display_name="Cuenta Bloqueada",
        role="repartidor",
        password=PASSWORD,
        must_change_password=True,
    )
    future = datetime.now(UTC) + timedelta(minutes=10)
    await set_user_fields(ctx, locked.id, locked_until=future)
    expired_lock = await create_user(
        ctx.factory,
        username="expirado-user",
        display_name="Bloqueo Expirado",
        role="operador",
        password=PASSWORD,
    )
    await set_user_fields(
        ctx, expired_lock.id, locked_until=datetime.now(UTC) - timedelta(minutes=1)
    )

    response = await ctx.client.get("/api/v1/users", headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert set(body) == USER_PAGE_KEYS
    assert body["page"] == 1
    assert body["page_size"] == 20
    assert body["total"] == 5
    assert len(body["items"]) == 5
    assert all(set(item) == USER_READ_KEYS for item in body["items"])
    text = response.text
    assert "password_hash" not in text
    assert "access_token" not in text
    assert "refresh_token" not in text
    assert "csrf" not in text.lower()
    assert "hash" not in text.lower()
    assert "$argon2" not in text

    by_id = {item["id"]: item for item in body["items"]}
    locked_item = by_id[str(locked.id)]
    assert locked_item["is_locked"] is True
    assert locked_item["must_change_password"] is True
    assert locked_item["locked_until"] is not None
    parsed_until = parse_iso(locked_item["locked_until"])
    assert abs((parsed_until - future).total_seconds()) < 2
    expired_item = by_id[str(expired_lock.id)]
    assert expired_item["is_locked"] is False
    assert expired_item["locked_until"] is None
    assert by_id[str(admin.id)]["role"] == "admin"

    by_role = await ctx.client.get("/api/v1/users", params={"role": "operador"}, headers=headers)
    assert by_role.status_code == 200
    assert {item["username"] for item in by_role.json()["items"]} == {
        "Buscar Operador",
        "expirado-user",
    }

    inactive_only = await ctx.client.get(
        "/api/v1/users", params={"is_active": "false"}, headers=headers
    )
    assert inactive_only.status_code == 200
    assert [item["id"] for item in inactive_only.json()["items"]] == [str(inactive.id)]

    searched = await ctx.client.get("/api/v1/users", params={"search": "inactiva"}, headers=headers)
    assert searched.status_code == 200
    assert [item["id"] for item in searched.json()["items"]] == [str(inactive.id)]

    first_page = await ctx.client.get(
        "/api/v1/users", params={"page": 1, "page_size": 2}, headers=headers
    )
    second_page = await ctx.client.get(
        "/api/v1/users", params={"page": 2, "page_size": 2}, headers=headers
    )
    assert first_page.status_code == 200
    assert second_page.status_code == 200
    assert len(first_page.json()["items"]) == 2
    assert len(second_page.json()["items"]) == 2
    assert set(first_page.json()["items"][0]) == USER_READ_KEYS
    assert {item["id"] for item in first_page.json()["items"]}.isdisjoint(
        {item["id"] for item in second_page.json()["items"]}
    )
    assert first_page.json()["total"] == 5
    assert operator.id is not None

    for params in (
        {"page": 0},
        {"page_size": 101},
        {"page_size": 0},
        {"role": "root"},
        {"is_active": "no-es-bool"},
        {"search": ""},
    ):
        invalid = await ctx.client.get("/api/v1/users", params=params, headers=headers)
        assert invalid.status_code == 422, params
        assert invalid.json()["code"] == "validation_error"

    anonymous = await ctx.client.get("/api/v1/users")
    assert anonymous.status_code == 401
    assert anonymous.json()["code"] == "unauthorized"


@pytest.mark.parametrize("role", ["operador", "supervisor", "repartidor"])
async def test_non_admin_cannot_manage_users(ctx, role: str) -> None:
    await _create_admin(ctx)
    target = await create_user(
        ctx.factory,
        username=f"objetivo-{role}",
        display_name=f"Objetivo {role}",
        role="operador",
        password=PASSWORD,
    )
    target_login = await _login_android(ctx, target.username)
    target_hash = await _db_user_by_id(ctx, target.id)
    original_hash = target_hash.password_hash
    actor = await create_user(
        ctx.factory,
        username=f"sin-permiso-{role}",
        display_name=f"Sin Permiso {role}",
        role=role,
        password=PASSWORD,
    )
    headers = await bearer_headers(ctx, actor)
    calls = [
        ("GET", "/api/v1/users", None),
        (
            "POST",
            "/api/v1/users",
            _create_payload(username=f"creado-{role}"),
        ),
        ("PATCH", f"/api/v1/users/{target.id}", {"display_name": "Cambio"}),
        ("POST", f"/api/v1/users/{target.id}/deactivate", None),
        ("POST", f"/api/v1/users/{target.id}/activate", None),
        ("POST", f"/api/v1/users/{target.id}/unlock", None),
        (
            "POST",
            f"/api/v1/users/{target.id}/reset-password",
            {"temporary_password": TEMP_PASSWORD},
        ),
    ]
    for method, path, payload in calls:
        response = await ctx.client.request(method, path, json=payload, headers=headers)
        assert response.status_code == 403, (method, path, response.text)
        assert response.json()["code"] == "forbidden"
        assert response.headers["content-type"].startswith("application/problem+json")

    denials = await db_events(ctx, user_id=actor.id, action="permission_denied")
    assert len(denials) == len(calls)
    assert all(event.result == "rejected" for event in denials)
    fresh = await _db_user_by_id(ctx, target.id)
    assert fresh.password_hash == original_hash
    assert fresh.is_active is True
    sessions = await db_sessions(ctx, target.id)
    assert len(sessions) == 1
    assert sessions[0].revoked_at is None
    tokens = await db_tokens(ctx, sessions[0].id)
    assert all(token.revoked_at is None for token in tokens)
    still_valid = await ctx.client.get(
        "/api/v1/clients",
        headers={"Authorization": f"Bearer {target_login['access_token']}"},
    )
    assert still_valid.status_code == 200
    assert await _user_count(ctx) == 3


async def test_create_user_is_active_unique_and_audited(ctx) -> None:
    admin, headers = await _admin_headers(ctx)
    payload = _create_payload(
        username="  NuevoUser  ",
        display_name="  Nuevo Usuario  ",
        role="supervisor",
    )
    created = await ctx.client.post("/api/v1/users", json=payload, headers=headers)
    assert created.status_code == 201, created.text
    body = created.json()
    assert set(body) == USER_READ_KEYS
    assert body["username"] == "NuevoUser"
    assert body["display_name"] == "Nuevo Usuario"
    assert body["role"] == "supervisor"
    assert body["is_active"] is True
    assert body["must_change_password"] is False
    assert body["is_locked"] is False
    assert body["locked_until"] is None
    assert created.headers["location"] == f"/api/v1/users/{body['id']}"
    assert "password_hash" not in created.text
    assert "initial_password" not in created.text
    assert "hash" not in created.text.lower()
    assert "$argon2" not in created.text

    fresh = await _db_user_by_id(ctx, uuid.UUID(body["id"]))
    assert fresh.password_hash.startswith("$argon2id$")
    assert fresh.password_hash != PASSWORD
    assert verify_password(PASSWORD, fresh.password_hash)
    events = await db_events(ctx, action="user_create")
    assert len(events) == 1
    assert events[0].user_id == fresh.id
    assert events[0].result == "success"

    login = await ctx.client.post(
        "/api/v1/auth/android/login",
        json={"username": "nuevouser", "password": PASSWORD},
    )
    assert login.status_code == 200
    assert login.json()["user"]["role"] == "supervisor"

    duplicate = await ctx.client.post(
        "/api/v1/users",
        json=_create_payload(
            username="  NUEVOUSER  ",
            display_name="Otro Nombre",
        ),
        headers=headers,
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["code"] == "username_conflict"
    assert duplicate.json()["title"] == "Nombre de usuario ya registrado"
    assert await _user_count(ctx) == 2
    rejected = await db_events(ctx, action="user_create")
    assert len(rejected) == 2
    assert sorted(event.result for event in rejected) == ["rejected", "success"]
    assert {event.user_id for event in rejected if event.result == "rejected"} == {admin.id}


async def test_create_user_rejects_invalid_fields_and_weak_password(ctx) -> None:
    _admin, headers = await _admin_headers(ctx)
    weak_cases = [
        {"username": "", "display_name": "Valido", "role": "operador"},
        {"username": "   ", "display_name": "Valido", "role": "operador"},
        {"username": "x" * 65, "display_name": "Valido", "role": "operador"},
        {"username": "valido", "display_name": "", "role": "operador"},
        {"username": "valido", "display_name": "   ", "role": "operador"},
        {"username": "valido", "display_name": "Valido", "role": "root"},
        {"username": "valido", "display_name": "Valido", "role": "operador"},
    ]
    for index, case in enumerate(weak_cases):
        payload = {
            **case,
            "initial_password": PASSWORD,
        }
        if index == 6:
            payload["extra"] = "no-permitido"
        response = await ctx.client.post("/api/v1/users", json=payload, headers=headers)
        assert response.status_code == 422, (case, response.text)
        assert response.json()["code"] == "validation_error"
    assert await _user_count(ctx) == 1

    password_cases = [
        {"username": "valido", "display_name": "Valido", "initial_password": "Corta1!"},
        {
            "username": "valido",
            "display_name": "Valido",
            "initial_password": "sinmayusculas1!",
        },
        {
            "username": "valido",
            "display_name": "Valido",
            "initial_password": "SINMINUSCULAS1!",
        },
        {
            "username": "valido",
            "display_name": "Valido",
            "initial_password": "SinDigitos!!!!",
        },
        {
            "username": "valido",
            "display_name": "Valido",
            "initial_password": "SinEspecial1234",
        },
        {
            "username": "valido",
            "display_name": "Valido",
            "initial_password": "A1!" + "a" * 126,
        },
        {
            "username": "Password123!",
            "display_name": "Valido",
            "initial_password": "Password123!",
        },
        {
            "username": "valido",
            "display_name": "VisibleClave123!",
            "initial_password": "VisibleClave123!",
        },
    ]
    for case in password_cases:
        response = await ctx.client.post(
            "/api/v1/users",
            json={**case, "role": "operador"},
            headers=headers,
        )
        assert response.status_code == 422, (case, response.text)
        assert response.json()["code"] == "password_policy_violation"
        assert response.json()["title"] == "Contraseña débil"
    assert await _user_count(ctx) == 1


async def test_update_user_role_applies_next_request_and_self_protection(ctx) -> None:
    admin, headers = await _admin_headers(ctx)
    target = await create_user(
        ctx.factory,
        username="editable-user",
        display_name="Nombre Original",
        role="operador",
        password=PASSWORD,
    )
    target_headers = await bearer_headers(ctx, target)
    assert (await ctx.client.get("/api/v1/users", headers=target_headers)).status_code == 403

    updated = await ctx.client.patch(
        f"/api/v1/users/{target.id}",
        json={"display_name": "  Nombre Nuevo  "},
        headers=headers,
    )
    assert updated.status_code == 200
    assert updated.json()["display_name"] == "Nombre Nuevo"
    assert updated.json()["role"] == "operador"
    assert updated.json()["username"] == "editable-user"

    promoted = await ctx.client.patch(
        f"/api/v1/users/{target.id}",
        json={"role": "admin"},
        headers=headers,
    )
    assert promoted.status_code == 200
    assert promoted.json()["role"] == "admin"
    allowed_now = await ctx.client.get("/api/v1/users", headers=target_headers)
    assert allowed_now.status_code == 200
    assert allowed_now.json()["total"] == 2

    demoted = await ctx.client.patch(
        f"/api/v1/users/{target.id}",
        json={"role": "supervisor"},
        headers=headers,
    )
    assert demoted.status_code == 200
    denied_now = await ctx.client.get("/api/v1/users", headers=target_headers)
    assert denied_now.status_code == 403
    assert denied_now.json()["code"] == "forbidden"

    self_demote = await ctx.client.patch(
        f"/api/v1/users/{admin.id}",
        json={"role": "operador"},
        headers=headers,
    )
    assert self_demote.status_code == 409
    assert self_demote.json()["code"] == "self_admin_role_removal_forbidden"
    assert (await _db_user_by_id(ctx, admin.id)).role == "admin"

    self_display = await ctx.client.patch(
        f"/api/v1/users/{admin.id}",
        json={"display_name": "Administrador Principal"},
        headers=headers,
    )
    assert self_display.status_code == 200
    assert self_display.json()["display_name"] == "Administrador Principal"
    assert self_display.json()["role"] == "admin"

    for payload in (
        {},
        {"display_name": "   "},
        {"username": "otro-username"},
    ):
        invalid = await ctx.client.patch(
            f"/api/v1/users/{target.id}", json=payload, headers=headers
        )
        assert invalid.status_code == 422, payload
        assert invalid.json()["code"] == "validation_error"

    events = await db_events(ctx, action="user_update")
    assert any(event.result == "success" and event.user_id == target.id for event in events)
    assert any(event.result == "rejected" and event.user_id == admin.id for event in events)


async def test_deactivate_blocks_login_revokes_sessions_and_preserves_data(ctx) -> None:
    _admin, headers = await _admin_headers(ctx)
    target = await create_user(
        ctx.factory,
        username="operador-baja",
        display_name="Operador Baja",
        role="operador",
        password=PASSWORD,
    )
    first_login = await _login_android(ctx, target.username)
    target_headers = {"Authorization": f"Bearer {first_login['access_token']}"}
    reception = await ctx.client.post(
        "/api/v1/receptions/manual", json=MANUAL_PAYLOAD, headers=target_headers
    )
    assert reception.status_code == 201, reception.text
    reception_id = uuid.UUID(reception.json()["id"])
    await _login_android(ctx, target.username)
    sessions_before = await db_sessions(ctx, target.id)
    assert len(sessions_before) == 2

    deactivated = await ctx.client.post(f"/api/v1/users/{target.id}/deactivate", headers=headers)
    assert deactivated.status_code == 200
    assert deactivated.json()["is_active"] is False
    assert set(deactivated.json()) == USER_READ_KEYS
    fresh = await _db_user_by_id(ctx, target.id)
    assert fresh.is_active is False
    assert fresh.password_hash.startswith("$argon2id$")

    async with ctx.factory() as session:
        stored_reception = await session.get(Reception, reception_id)
        assert stored_reception is not None
        assert stored_reception.user_id == target.id

    sessions = await db_sessions(ctx, target.id)
    assert len(sessions) == 2
    assert all(item.revoked_at is not None for item in sessions)
    for item in sessions:
        tokens = await db_tokens(ctx, item.id)
        assert tokens and all(token.revoked_at is not None for token in tokens)

    rejected_token = await ctx.client.get(
        "/api/v1/clients",
        headers={"Authorization": f"Bearer {first_login['access_token']}"},
    )
    assert rejected_token.status_code == 401
    assert rejected_token.json()["code"] == "unauthorized"
    blocked_login = await ctx.client.post(
        "/api/v1/auth/android/login",
        json={"username": target.username, "password": PASSWORD},
    )
    assert blocked_login.status_code == 401
    assert blocked_login.json()["code"] == "invalid_credentials"

    events = await db_events(ctx, action="user_deactivate")
    assert [event.result for event in events] == ["success"]
    assert events[0].user_id == target.id
    revokes = await db_events(ctx, action="session_revoke")
    assert any(event.user_id == target.id for event in revokes)

    reactivated = await ctx.client.post(f"/api/v1/users/{target.id}/activate", headers=headers)
    assert reactivated.status_code == 200
    assert reactivated.json()["is_active"] is True
    old_token_still_rejected = await ctx.client.get(
        "/api/v1/clients",
        headers={"Authorization": f"Bearer {first_login['access_token']}"},
    )
    assert old_token_still_rejected.status_code == 401
    relogin = await _login_android(ctx, target.username)
    access_ok = await ctx.client.get(
        "/api/v1/clients",
        headers={"Authorization": f"Bearer {relogin['access_token']}"},
    )
    assert access_ok.status_code == 200
    activate_events = await db_events(ctx, action="user_activate")
    assert [event.result for event in activate_events] == ["success"]
    assert activate_events[0].user_id == target.id


async def test_admin_cannot_deactivate_self(ctx) -> None:
    admin, headers = await _admin_headers(ctx)
    response = await ctx.client.post(f"/api/v1/users/{admin.id}/deactivate", headers=headers)
    assert response.status_code == 409
    assert response.json()["code"] == "self_deactivation_forbidden"
    fresh = await _db_user_by_id(ctx, admin.id)
    assert fresh.is_active is True
    sessions = await db_sessions(ctx, admin.id)
    assert all(item.revoked_at is None for item in sessions)
    events = await db_events(ctx, action="user_deactivate")
    assert [event.result for event in events] == ["rejected"]
    assert events[0].user_id == admin.id


async def test_unlock_user_clears_lock_and_restores_login(ctx) -> None:
    _admin, headers = await _admin_headers(ctx)
    target = await create_user(
        ctx.factory,
        username="bloqueado",
        display_name="Usuario Bloqueado",
        role="operador",
        password=PASSWORD,
    )
    for _ in range(5):
        failed = await ctx.client.post(
            "/api/v1/auth/android/login",
            json={"username": target.username, "password": "Incorrecta123!"},
        )
        assert failed.status_code == 401
        assert failed.json()["code"] == "invalid_credentials"
    locked_row = await _db_user_by_id(ctx, target.id)
    assert locked_row.locked_until is not None
    listed = await ctx.client.get("/api/v1/users", params={"search": "bloqueado"}, headers=headers)
    assert listed.status_code == 200
    item = listed.json()["items"][0]
    assert item["is_locked"] is True
    assert item["locked_until"] is not None

    blocked = await ctx.client.post(
        "/api/v1/auth/android/login",
        json={"username": target.username, "password": PASSWORD},
    )
    assert blocked.status_code == 401
    assert blocked.json()["code"] == "invalid_credentials"
    assert await db_sessions(ctx, target.id) == []

    unlocked = await ctx.client.post(f"/api/v1/users/{target.id}/unlock", headers=headers)
    assert unlocked.status_code == 200
    assert unlocked.json()["is_locked"] is False
    assert unlocked.json()["locked_until"] is None
    fresh = await _db_user_by_id(ctx, target.id)
    assert fresh.failed_attempts == 0
    assert fresh.failed_attempt_window_started_at is None
    assert fresh.locked_until is None
    events = await db_events(ctx, action="account_unlock")
    assert [event.result for event in events] == ["success"]
    assert events[0].user_id == target.id

    allowed = await ctx.client.post(
        "/api/v1/auth/android/login",
        json={"username": target.username, "password": PASSWORD},
    )
    assert allowed.status_code == 200


async def test_reset_password_lifecycle_and_pending_restrictions(ctx) -> None:
    admin, headers = await _admin_headers(ctx)
    target = await create_user(
        ctx.factory,
        username="reset-target",
        display_name="Reset Target",
        role="operador",
        password=PASSWORD,
    )
    await _login_android(ctx, target.username)
    await _login_android(ctx, target.username)
    old = await _db_user_by_id(ctx, target.id)
    old_hash = old.password_hash
    old_sessions = await db_sessions(ctx, target.id)
    assert len(old_sessions) == 2

    reset = await ctx.client.post(
        f"/api/v1/users/{target.id}/reset-password",
        json={"temporary_password": TEMP_PASSWORD},
        headers=headers,
    )
    assert reset.status_code == 200, reset.text
    body = reset.json()
    assert set(body) == USER_READ_KEYS
    assert body["must_change_password"] is True
    assert body["is_active"] is True
    assert "password_hash" not in reset.text
    assert "temporary_password" not in reset.text
    fresh = await _db_user_by_id(ctx, target.id)
    assert fresh.password_hash != old_hash
    assert fresh.password_hash.startswith("$argon2id$")
    assert verify_password(TEMP_PASSWORD, fresh.password_hash)
    assert verify_password(PASSWORD, fresh.password_hash) is False
    assert fresh.must_change_password is True
    sessions = await db_sessions(ctx, target.id)
    assert all(item.revoked_at is not None for item in sessions)
    for item in sessions:
        tokens = await db_tokens(ctx, item.id)
        assert tokens and all(token.revoked_at is not None for token in tokens)
    reset_events = await db_events(ctx, action="password_reset")
    assert [(event.result, event.user_id) for event in reset_events] == [("success", target.id)]
    revoke_events = await db_events(ctx, action="session_revoke")
    assert any(event.user_id == target.id for event in revoke_events)

    pending_login = await _login_android(ctx, target.username, TEMP_PASSWORD)
    assert pending_login["user"] == {
        "id": str(target.id),
        "username": "reset-target",
        "display_name": "Reset Target",
        "role": "operador",
        "must_change_password": True,
    }
    pending_access = str(pending_login["access_token"])
    pending_refresh = str(pending_login["refresh_token"])
    extra_login = await _login_android(ctx, target.username, TEMP_PASSWORD)
    logout_pending = await ctx.client.post(
        "/api/v1/auth/logout",
        headers={"Authorization": f"Bearer {extra_login['access_token']}"},
    )
    assert logout_pending.status_code == 204

    denied = await ctx.client.get(
        "/api/v1/clients",
        headers={"Authorization": f"Bearer {pending_access}"},
    )
    assert denied.status_code == 403
    assert denied.json()["code"] == "forbidden"
    denials = await db_events(ctx, user_id=target.id, action="permission_denied")
    assert len(denials) == 1
    assert denials[0].result == "rejected"

    refreshed = await ctx.client.post(
        "/api/v1/auth/android/refresh",
        json={"refresh_token": pending_refresh},
    )
    assert refreshed.status_code == 200
    assert refreshed.json()["user"]["must_change_password"] is True
    new_access = str(refreshed.json()["access_token"])

    changed = await ctx.client.put(
        "/api/v1/auth/password",
        json={"current_password": TEMP_PASSWORD, "new_password": NEW_PASSWORD},
        headers={"Authorization": f"Bearer {new_access}"},
    )
    assert changed.status_code == 204
    old_access_after = await ctx.client.get(
        "/api/v1/clients",
        headers={"Authorization": f"Bearer {new_access}"},
    )
    assert old_access_after.status_code == 401
    cleared = await _db_user_by_id(ctx, target.id)
    assert cleared.must_change_password is False
    assert verify_password(NEW_PASSWORD, cleared.password_hash)
    change_events = await db_events(ctx, user_id=target.id, action="password_change")
    assert [(event.action, event.result) for event in change_events] == [
        ("password_change", "success")
    ]

    final_login = await _login_android(ctx, target.username, NEW_PASSWORD)
    assert final_login["user"]["must_change_password"] is False
    allowed = await ctx.client.get(
        "/api/v1/clients",
        headers={"Authorization": f"Bearer {final_login['access_token']}"},
    )
    assert allowed.status_code == 200
    assert admin.id is not None


async def test_reset_password_rejects_weak_self_and_leaves_data_intact(ctx) -> None:
    admin, headers = await _admin_headers(ctx)
    target = await create_user(
        ctx.factory,
        username="TargetClave123!",
        display_name="VisibleClave123!",
        role="operador",
        password=PASSWORD,
    )
    target_login = await _login_android(ctx, target.username)
    original = await _db_user_by_id(ctx, target.id)
    original_hash = original.password_hash
    weak_passwords = [
        "Corta1!",
        "sinmayusculas1!",
        "SINMINUSCULAS1!",
        "SinDigitos!!!!",
        "SinEspecial1234",
        "ConEspacio 123",
        "A1!" + "a" * 126,
        "targetclave123!",
        "visibleclave123!",
    ]
    for weak in weak_passwords:
        response = await ctx.client.post(
            f"/api/v1/users/{target.id}/reset-password",
            json={"temporary_password": weak},
            headers=headers,
        )
        assert response.status_code == 422, (weak, response.text)
        assert response.json()["code"] == "password_policy_violation"
        fresh = await _db_user_by_id(ctx, target.id)
        assert fresh.password_hash == original_hash
        assert fresh.must_change_password is False
        sessions = await db_sessions(ctx, target.id)
        assert all(item.revoked_at is None for item in sessions)
        for item in sessions:
            tokens = await db_tokens(ctx, item.id)
            assert all(token.revoked_at is None for token in tokens)
        still_valid = await ctx.client.get(
            "/api/v1/clients",
            headers={"Authorization": f"Bearer {target_login['access_token']}"},
        )
        assert still_valid.status_code == 200
    rejected = await db_events(ctx, action="password_reset")
    assert len(rejected) == len(weak_passwords)
    assert all(event.result == "rejected" for event in rejected)
    assert {event.user_id for event in rejected} == {target.id}

    admin_row = await _db_user_by_id(ctx, admin.id)
    admin_hash = admin_row.password_hash
    admin_sessions = await db_sessions(ctx, admin.id)
    admin_login = await _login_android(ctx, admin.username)
    self_reset = await ctx.client.post(
        f"/api/v1/users/{admin.id}/reset-password",
        json={"temporary_password": TEMP_PASSWORD},
        headers=headers,
    )
    assert self_reset.status_code == 409
    assert self_reset.json()["code"] == "self_password_reset_forbidden"
    fresh_admin = await _db_user_by_id(ctx, admin.id)
    assert fresh_admin.password_hash == admin_hash
    assert fresh_admin.must_change_password is False
    current_sessions = await db_sessions(ctx, admin.id)
    assert len(current_sessions) == len(admin_sessions) + 1
    assert all(item.revoked_at is None for item in current_sessions)
    self_denials = [
        event
        for event in await db_events(ctx, action="password_reset")
        if event.user_id == admin.id
    ]
    assert len(self_denials) == 1
    assert self_denials[0].result == "rejected"
    assert admin_login["user"]["username"] == ADMIN_USERNAME


async def test_missing_users_return_not_found(ctx) -> None:
    admin, headers = await _admin_headers(ctx)
    unknown = uuid.uuid4()
    calls = [
        ("PATCH", f"/api/v1/users/{unknown}", {"display_name": "Nadie"}),
        ("POST", f"/api/v1/users/{unknown}/deactivate", None),
        ("POST", f"/api/v1/users/{unknown}/activate", None),
        ("POST", f"/api/v1/users/{unknown}/unlock", None),
        (
            "POST",
            f"/api/v1/users/{unknown}/reset-password",
            {"temporary_password": TEMP_PASSWORD},
        ),
    ]
    for method, path, payload in calls:
        response = await ctx.client.request(method, path, json=payload, headers=headers)
        assert response.status_code == 404, (method, path, response.text)
        assert response.json()["code"] == "user_not_found"
        assert response.json()["status"] == 404
        assert response.headers["content-type"].startswith("application/problem+json")
    rejected = await db_events(ctx, user_id=admin.id)
    reset_events = [event for event in rejected if event.action == "password_reset"]
    assert any(event.result == "rejected" for event in reset_events)
    assert len([event for event in rejected if event.result == "rejected"]) >= 5


async def test_last_admin_protection_in_services(ctx) -> None:
    admin = await create_user(
        ctx.factory,
        username="unico-admin",
        display_name="Unico Admin",
        role="admin",
        password=PASSWORD,
    )
    other = await create_user(
        ctx.factory,
        username="otro-operador",
        display_name="Otro Operador",
        role="operador",
        password=PASSWORD,
    )
    async with ctx.factory() as session:
        uow = UnitOfWork(session)
        with pytest.raises(LastAdminProtection):
            await update_user(
                uow,
                actor_id=other.id,
                user_id=admin.id,
                display_name=None,
                role="operador",
            )
    fresh_admin = await _db_user_by_id(ctx, admin.id)
    assert fresh_admin.role == "admin"
    update_events = await db_events(ctx, action="user_update")
    assert [event.result for event in update_events] == ["rejected"]
    assert update_events[0].user_id == admin.id

    async with ctx.factory() as session:
        uow = UnitOfWork(session)
        with pytest.raises(LastAdminProtection):
            await deactivate_user(uow, actor_id=other.id, user_id=admin.id)
    fresh_admin = await _db_user_by_id(ctx, admin.id)
    assert fresh_admin.is_active is True
    deactivate_events = await db_events(ctx, action="user_deactivate")
    assert [event.result for event in deactivate_events] == ["rejected"]


async def test_service_field_validation_guards(ctx) -> None:
    admin = await create_user(
        ctx.factory,
        username="service-admin",
        display_name="Service Admin",
        role="admin",
        password=PASSWORD,
    )
    target = await create_user(
        ctx.factory,
        username="service-target",
        display_name="Service Target",
        role="operador",
        password=PASSWORD,
    )
    with pytest.raises(InvalidUserData):
        async with ctx.factory() as session:
            await create_user_service(
                UnitOfWork(session),
                actor_id=admin.id,
                username="   ",
                display_name="Valido",
                role="operador",
                initial_password=PASSWORD,
            )
    with pytest.raises(InvalidUserData):
        async with ctx.factory() as session:
            await create_user_service(
                UnitOfWork(session),
                actor_id=admin.id,
                username="valido",
                display_name="Valido",
                role="root",
                initial_password=PASSWORD,
            )
    with pytest.raises(InvalidUserData):
        async with ctx.factory() as session:
            await update_user(
                UnitOfWork(session),
                actor_id=admin.id,
                user_id=target.id,
                display_name="   ",
                role=None,
            )
    with pytest.raises(InvalidUserData):
        async with ctx.factory() as session:
            await update_user(
                UnitOfWork(session),
                actor_id=admin.id,
                user_id=target.id,
                display_name=None,
                role="root",
            )
    assert (await _db_user_by_id(ctx, target.id)).display_name == "Service Target"


async def test_initialize_first_admin_service_authorization_and_rules(ctx) -> None:
    settings = ctx.settings.model_copy(update={"platform_admin_token": "platform-secret-token"})

    async def call(**overrides: object):
        async with ctx.factory() as session:
            params: dict[str, object] = {
                "platform_token": "platform-secret-token",
                "username": "rootadmin",
                "display_name": "Root Admin",
                "password": PASSWORD,
            }
            params.update(overrides)
            return await initialize_first_admin(UnitOfWork(session), settings, **params)

    with pytest.raises(PlatformAuthorizationRequired):
        await call(platform_token=None)
    with pytest.raises(PlatformAuthorizationRequired):
        await call(platform_token="token-incorrecto")
    with pytest.raises(PlatformAuthorizationRequired):
        await call(platform_token="clave-con-ñ")
    with pytest.raises(FirstAdminInitRejected):
        await call(username="   ")
    with pytest.raises(PasswordPolicyViolation):
        await call(password="Corta1!")

    taken = await create_user(
        ctx.factory,
        username="taken-user",
        display_name="Taken User",
        role="operador",
        password=PASSWORD,
    )
    with pytest.raises(UsernameConflict):
        await call(username="  TAKEN-USER  ")
    assert taken.id is not None
    assert await _user_count(ctx) == 1

    dormant = await create_user(
        ctx.factory,
        username="dormant-admin",
        display_name="Dormant Admin",
        role="admin",
        password=PASSWORD,
        is_active=False,
    )
    created = await call()
    assert created.role == "admin"
    assert created.is_active is True
    assert created.username == "rootadmin"
    assert created.password_hash.startswith("$argon2id$")
    assert verify_password(PASSWORD, created.password_hash)
    assert dormant.id is not None
    assert await _user_count(ctx) == 3

    with pytest.raises(FirstAdminAlreadyExists):
        await call(username="otro-admin", display_name="Otro Admin")

    events = await db_events(ctx, action="first_admin_init")
    assert [event.result for event in events].count("success") == 1
    assert all(event.result in ("success", "rejected") for event in events)
    assert any(event.user_id == created.id for event in events)
    assert any(event.user_id is None and event.result == "rejected" for event in events)


@pytest.mark.parametrize("configured", ["", "   "])
async def test_initialize_first_admin_rejects_blank_configured_token(ctx, configured: str) -> None:
    settings = ctx.settings.model_copy(update={"platform_admin_token": configured})
    async with ctx.factory() as session:
        with pytest.raises(PlatformAuthorizationRequired):
            await initialize_first_admin(
                UnitOfWork(session),
                settings,
                platform_token=configured,
                username="rootadmin",
                display_name="Root Admin",
                password=PASSWORD,
            )
    assert await _user_count(ctx) == 0
    events = await db_events(ctx, action="first_admin_init")
    assert [event.result for event in events] == ["rejected"]


async def test_security_events_are_utc_and_have_no_sensitive_data(ctx) -> None:
    admin, headers = await _admin_headers(ctx)
    target = await create_user(
        ctx.factory,
        username="privado-user",
        display_name="Nombre Privado",
        role="operador",
        password=PASSWORD,
    )
    login = await _login_android(ctx, target.username)
    before = datetime.now(UTC) - timedelta(seconds=1)
    created = await ctx.client.post(
        "/api/v1/users",
        json=_create_payload(username="event-user", display_name="Evento Visible"),
        headers=headers,
    )
    assert created.status_code == 201
    await ctx.client.post(
        f"/api/v1/users/{target.id}/reset-password",
        json={"temporary_password": TEMP_PASSWORD},
        headers=headers,
    )
    after = datetime.now(UTC) + timedelta(seconds=1)
    async with ctx.factory() as session:
        events = (await session.scalars(select(SecurityEvent).order_by(SecurityEvent.id))).all()
    assert events
    sensitive = [
        PASSWORD,
        TEMP_PASSWORD,
        target.username,
        target.display_name,
        admin.username,
        admin.display_name,
        "privado-user",
        "Nombre Privado",
        str(login["access_token"]),
        str(login["refresh_token"]),
        (await _db_user_by_id(ctx, target.id)).password_hash,
    ]
    for event in events:
        occurred = event.occurred_at
        if occurred.tzinfo is None:
            occurred = occurred.replace(tzinfo=UTC)
        assert before <= occurred <= after
        values = " ".join(
            [
                str(event.id),
                str(event.user_id),
                event.action,
                event.result,
                occurred.isoformat(),
            ]
        )
        assert "cookie" not in values
        for secret in sensitive:
            assert secret not in values
    assert {event.action for event in events} >= {
        "login",
        "user_create",
        "password_reset",
    }
    assert target.id != admin.id


async def test_no_public_registration_or_first_admin_endpoint(ctx) -> None:
    await _create_admin(ctx)
    attempts = [
        ("/api/v1/auth/register", {"username": "ana", "password": PASSWORD}),
        (
            "/api/v1/users/init-admin",
            {
                "username": "ana",
                "display_name": "Ana",
                "password": PASSWORD,
            },
        ),
        ("/api/v1/register", {"username": "ana", "password": PASSWORD}),
    ]
    for path, payload in attempts:
        response = await ctx.client.post(path, json=payload)
        assert response.status_code in (404, 405), (path, response.status_code)
    assert await _user_count(ctx) == 1
