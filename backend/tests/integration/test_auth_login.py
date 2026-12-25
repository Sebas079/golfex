"""Login web/Android, normalizacion, rechazos genericos y bloqueo (T-001, T-006)."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta

import pytest
from auth_helpers import db_events, db_sessions, db_tokens, db_user, set_user_fields
from conftest import TEST_PASSWORD, create_user
from sqlalchemy import func, select

from app.core.security import hash_opaque_token, verify_password
from app.db.models import Package, Reception, User

PASSWORD = TEST_PASSWORD


async def test_web_login_sets_secure_cookies_and_returns_session(ctx) -> None:
    user = await create_user(
        ctx.factory,
        username="OperadorUno",
        display_name="Operador Uno",
        role="supervisor",
        password=PASSWORD,
    )

    response = await ctx.client.post(
        "/api/v1/auth/web/login",
        json={"username": "  operadoruno  ", "password": PASSWORD},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["user"] == {
        "id": str(user.id),
        "username": "OperadorUno",
        "display_name": "Operador Uno",
        "role": "supervisor",
        "must_change_password": False,
    }
    assert body["csrf_token"]
    now = datetime.now(UTC)
    access_exp = datetime.fromisoformat(body["access_token_expires_at"])
    absolute_exp = datetime.fromisoformat(body["absolute_expires_at"])
    assert timedelta(0) < access_exp - now <= timedelta(minutes=15, seconds=5)
    assert (
        timedelta(days=6, hours=23) < absolute_exp - now <= timedelta(days=7, seconds=5)
    )

    set_cookie_headers = response.headers.get_list("set-cookie")
    assert len(set_cookie_headers) == 2
    joined = " | ".join(set_cookie_headers).lower()
    assert "goflex_access=" in joined
    assert "goflex_refresh=" in joined
    assert joined.count("httponly") == 2
    assert joined.count("secure") == 2
    assert joined.count("samesite=strict") == 2
    assert joined.count("path=/api/v1") == 2

    sessions = await db_sessions(ctx, user.id)
    assert len(sessions) == 1
    auth_session = sessions[0]
    assert auth_session.channel == "web"
    assert auth_session.revoked_at is None
    assert auth_session.csrf_token_hash == hash_opaque_token(body["csrf_token"])
    assert auth_session.csrf_token_hash != body["csrf_token"].encode()

    tokens = await db_tokens(ctx, auth_session.id)
    assert len(tokens) == 1
    refresh_cookie = response.cookies.get("goflex_refresh")
    assert refresh_cookie
    assert tokens[0].token_hash == hash_opaque_token(refresh_cookie)
    assert tokens[0].token_hash != refresh_cookie.encode()
    assert tokens[0].used_at is None
    assert tokens[0].revoked_at is None

    fresh = await db_user(ctx, "OperadorUno")
    assert fresh.password_hash.startswith("$argon2id$")
    assert fresh.password_hash != PASSWORD
    assert verify_password(PASSWORD, fresh.password_hash)


async def test_android_login_returns_token_pair_without_cookies(ctx) -> None:
    user = await create_user(ctx.factory, username="appuser", password=PASSWORD)

    response = await ctx.client.post(
        "/api/v1/auth/android/login",
        json={"username": "APPUSER", "password": PASSWORD},
    )

    assert response.status_code == 200
    assert response.headers.get_list("set-cookie") == []
    body = response.json()
    assert body["user"]["username"] == "appuser"
    assert body["access_token"]
    assert body["refresh_token"]
    headers = response.headers
    assert "set-cookie" not in headers

    now = datetime.now(UTC)
    access_exp = datetime.fromisoformat(body["access_token_expires_at"])
    absolute_exp = datetime.fromisoformat(body["absolute_expires_at"])
    refresh_exp = datetime.fromisoformat(body["refresh_token_expires_at"])
    assert timedelta(0) < access_exp - now <= timedelta(minutes=15, seconds=5)
    assert (
        timedelta(days=29, hours=23)
        < absolute_exp - now
        <= timedelta(days=30, seconds=5)
    )
    assert refresh_exp == absolute_exp

    sessions = await db_sessions(ctx, user.id)
    assert len(sessions) == 1
    assert sessions[0].channel == "android"
    assert sessions[0].csrf_token_hash is None
    tokens = await db_tokens(ctx, sessions[0].id)
    assert len(tokens) == 1
    assert tokens[0].token_hash == hash_opaque_token(body["refresh_token"])


async def test_channel_is_server_determined_and_extra_fields_rejected(ctx) -> None:
    await create_user(ctx.factory, username="canal", password=PASSWORD)

    web = await ctx.client.post(
        "/api/v1/auth/web/login",
        json={"username": "canal", "password": PASSWORD, "channel": "android"},
    )
    android = await ctx.client.post(
        "/api/v1/auth/android/login",
        json={"username": "canal", "password": PASSWORD, "channel": "web"},
    )

    assert web.status_code == 422
    assert web.json()["code"] == "validation_error"
    assert android.status_code == 422
    assert android.json()["code"] == "validation_error"


async def test_invalid_credentials_inactive_and_unknown_are_generic(ctx) -> None:
    active = await create_user(ctx.factory, username="activo", password=PASSWORD)
    inactive = await create_user(
        ctx.factory,
        username="inactivo",
        password=PASSWORD,
        is_active=False,
    )

    wrong = await ctx.client.post(
        "/api/v1/auth/android/login",
        json={"username": "activo", "password": "Incorrecta123!"},
    )
    unknown = await ctx.client.post(
        "/api/v1/auth/android/login",
        json={"username": "fantasma", "password": PASSWORD},
    )
    blocked = await ctx.client.post(
        "/api/v1/auth/android/login",
        json={"username": "inactivo", "password": PASSWORD},
    )

    for response in (wrong, unknown, blocked):
        assert response.status_code == 401
        assert response.json()["code"] == "invalid_credentials"
        assert response.json()["detail"] == "Usuario o contraseña incorrectos."
        assert response.json()["title"] == "Credenciales inválidas"

    assert await db_sessions(ctx, active.id) == []
    assert await db_sessions(ctx, inactive.id) == []

    failures = await db_events(ctx, action="login")
    assert len(failures) == 3
    assert all(event.result == "failure" for event in failures)
    assert {event.user_id for event in failures} == {active.id, inactive.id, None}


async def test_lockout_after_five_failures_blocks_even_correct_password(ctx) -> None:
    user = await create_user(ctx.factory, username="bloqueado", password=PASSWORD)

    for attempt in range(4):
        response = await ctx.client.post(
            "/api/v1/auth/android/login",
            json={"username": "bloqueado", "password": "MalaClave123!"},
        )
        assert response.status_code == 401
        fresh = await db_user(ctx, "bloqueado")
        assert fresh.failed_attempts == attempt + 1
        assert fresh.locked_until is None

    fifth = await ctx.client.post(
        "/api/v1/auth/android/login",
        json={"username": "bloqueado", "password": "MalaClave123!"},
    )
    assert fifth.status_code == 401
    fresh = await db_user(ctx, "bloqueado")
    assert fresh.failed_attempts == 5
    assert fresh.locked_until is not None
    locked_until = fresh.locked_until
    if locked_until.tzinfo is None:
        locked_until = locked_until.replace(tzinfo=UTC)
    remaining = locked_until - datetime.now(UTC)
    assert (
        timedelta(minutes=14, seconds=50)
        < remaining
        <= timedelta(minutes=15, seconds=5)
    )

    # Cuenta bloqueada: incluso la contrasena correcta se rechaza sin crear sesion.
    correct = await ctx.client.post(
        "/api/v1/auth/android/login",
        json={"username": "bloqueado", "password": PASSWORD},
    )
    assert correct.status_code == 401
    assert correct.json()["code"] == "invalid_credentials"
    assert await db_sessions(ctx, user.id) == []
    still = await db_user(ctx, "bloqueado")
    assert still.failed_attempts == 5

    locks = await db_events(ctx, user_id=user.id, action="account_lock")
    assert len(locks) == 1
    assert locks[0].result == "success"

    # Expiracion del bloqueo: habilita login y reinicia contador (RF-025).
    await set_user_fields(
        ctx, user.id, locked_until=datetime.now(UTC) - timedelta(seconds=1)
    )
    unlocked = await ctx.client.post(
        "/api/v1/auth/android/login",
        json={"username": "bloqueado", "password": PASSWORD},
    )
    assert unlocked.status_code == 200
    after = await db_user(ctx, "bloqueado")
    assert after.failed_attempts == 0
    assert after.failed_attempt_window_started_at is None
    assert after.locked_until is None
    unlock_events = await db_events(ctx, user_id=user.id, action="account_unlock")
    assert len(unlock_events) == 1
    assert unlock_events[0].result == "success"


async def test_success_resets_counter_and_window_expiry_restarts(ctx) -> None:
    user = await create_user(ctx.factory, username="ventana", password=PASSWORD)

    for _ in range(2):
        await ctx.client.post(
            "/api/v1/auth/android/login",
            json={"username": "ventana", "password": "MalaClave123!"},
        )
    assert (await db_user(ctx, "ventana")).failed_attempts == 2

    success = await ctx.client.post(
        "/api/v1/auth/android/login",
        json={"username": "ventana", "password": PASSWORD},
    )
    assert success.status_code == 200
    fresh = await db_user(ctx, "ventana")
    assert fresh.failed_attempts == 0
    assert fresh.failed_attempt_window_started_at is None

    # Un fallo abre ventana; si la ventana ya vencio, el siguiente fallo la reinicia.
    await ctx.client.post(
        "/api/v1/auth/android/login",
        json={"username": "ventana", "password": "MalaClave123!"},
    )
    assert (await db_user(ctx, "ventana")).failed_attempts == 1
    await set_user_fields(
        ctx,
        user.id,
        failed_attempt_window_started_at=datetime.now(UTC) - timedelta(minutes=16),
    )
    await ctx.client.post(
        "/api/v1/auth/android/login",
        json={"username": "ventana", "password": "MalaClave123!"},
    )
    window_reset = await db_user(ctx, "ventana")
    assert window_reset.failed_attempts == 1
    assert window_reset.failed_attempt_window_started_at is not None


async def test_concurrent_failed_attempts_lock_atomically(ctx) -> None:
    user = await create_user(ctx.factory, username="concurrente", password=PASSWORD)

    responses = await asyncio.gather(
        *[
            ctx.client.post(
                "/api/v1/auth/android/login",
                json={"username": "concurrente", "password": "MalaClave123!"},
            )
            for _ in range(6)
        ]
    )

    assert all(response.status_code == 401 for response in responses)
    fresh = await db_user(ctx, "concurrente")
    assert fresh.locked_until is not None
    assert fresh.failed_attempts >= 5
    locks = await db_events(ctx, user_id=user.id, action="account_lock")
    assert len(locks) == 1
    assert await db_sessions(ctx, user.id) == []


async def test_failed_login_events_do_not_store_identity_or_secrets(ctx) -> None:
    secret_password = "SuperSecreta123!"
    user = await create_user(
        ctx.factory, username="persona.secreta", password=secret_password
    )

    await ctx.client.post(
        "/api/v1/auth/android/login",
        json={"username": "persona.secreta", "password": secret_password},
    )
    await ctx.client.post(
        "/api/v1/auth/android/login",
        json={"username": "persona.secreta", "password": "OtraClave123!"},
    )

    events = await db_events(ctx, user_id=user.id)
    assert {event.action for event in events} >= {"login"}
    columns = set(type(events[0]).__table__.columns.keys())
    assert columns == {"id", "occurred_at", "user_id", "action", "result"}
    rendered = " ".join(
        f"{event.action} {event.result} {event.user_id}" for event in events
    )
    assert "persona.secreta" not in rendered
    assert secret_password not in rendered
    assert "OtraClave123!" not in rendered


async def test_packages_not_modified_on_failed_login(ctx) -> None:
    await create_user(ctx.factory, username="sin-sesion", password=PASSWORD)

    await ctx.client.post(
        "/api/v1/auth/android/login",
        json={"username": "sin-sesion", "password": "MalaClave123!"},
    )

    async with ctx.factory() as session:
        packages = await session.scalar(select(func.count()).select_from(Package))
        receptions = await session.scalar(select(func.count()).select_from(Reception))
    assert packages == 0
    assert receptions == 0


@pytest.mark.parametrize(
    ("username", "password"),
    [("", "x"), ("a" * 65, "x"), ("user", ""), ("user", "x" * 129)],
)
async def test_login_schema_validation_errors(
    ctx, username: str, password: str
) -> None:
    response = await ctx.client.post(
        "/api/v1/auth/android/login",
        json={"username": username, "password": password},
    )

    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"


async def test_login_normalizes_unicode_case_and_trims(ctx) -> None:
    user: User = await create_user(
        ctx.factory, username="Usuario.Mixto", password=PASSWORD
    )

    response = await ctx.client.post(
        "/api/v1/auth/android/login",
        json={"username": "  USUARIO.MIXTO\t", "password": PASSWORD},
    )

    assert response.status_code == 200
    assert response.json()["user"]["id"] == str(user.id)
    assert response.json()["user"]["username"] == "Usuario.Mixto"
