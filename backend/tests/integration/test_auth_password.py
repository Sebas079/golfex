"""Politica y cambio de contrasena propia, y marca de cambio obligatorio (T-005)."""

from __future__ import annotations

import pytest
from auth_helpers import (
    SCAN_PAYLOAD,
    db_events,
    db_sessions,
    db_tokens,
    db_user,
)
from conftest import TEST_PASSWORD, create_user
from sqlalchemy import func, select

from app.core.security import verify_password
from app.db.models import Package

PASSWORD = TEST_PASSWORD
NEW_PASSWORD = "NuevaClave123!"


async def _login_android_token(ctx, username: str, password: str = PASSWORD) -> str:
    response = await ctx.client.post(
        "/api/v1/auth/android/login",
        json={"username": username, "password": password},
    )
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


async def test_wrong_current_password_rejects_without_changes(ctx) -> None:
    user = await create_user(ctx.factory, username="pwduser", password=PASSWORD)
    token = await _login_android_token(ctx, "pwduser")
    before = (await db_user(ctx, "pwduser")).password_hash

    response = await ctx.client.put(
        "/api/v1/auth/password",
        json={"current_password": "Incorrecta123!", "new_password": NEW_PASSWORD},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 422
    assert response.json()["code"] == "current_password_invalid"
    assert response.json()["title"] == "Contraseña actual incorrecta"
    fresh = await db_user(ctx, "pwduser")
    assert fresh.password_hash == before
    assert verify_password(PASSWORD, fresh.password_hash)
    sessions = await db_sessions(ctx, user.id)
    assert all(session.revoked_at is None for session in sessions)
    events = await db_events(ctx, user_id=user.id, action="password_change")
    assert len(events) == 1
    assert events[0].result == "rejected"

    still_valid = await ctx.client.get(
        "/api/v1/packages", headers={"Authorization": f"Bearer {token}"}
    )
    assert still_valid.status_code == 200


@pytest.mark.parametrize(
    "weak",
    [
        "Corta1!",
        "sinmayusculas1!",
        "SINMINUSCULAS1!",
        "SinDigitos!!!!",
        "SinEspecial1234",
        "ConEspacio 123",
        "A1!" + "a" * 126,  # 129 caracteres
    ],
)
async def test_weak_new_passwords_are_rejected(ctx, weak: str) -> None:
    user = await create_user(ctx.factory, username="weakuser", password=PASSWORD)
    token = await _login_android_token(ctx, "weakuser")
    before = (await db_user(ctx, "weakuser")).password_hash

    response = await ctx.client.put(
        "/api/v1/auth/password",
        json={"current_password": PASSWORD, "new_password": weak},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 422
    assert response.json()["code"] == "password_policy_violation"
    assert response.json()["title"] == "Contraseña débil"
    fresh = await db_user(ctx, "weakuser")
    assert fresh.password_hash == before
    assert all(
        session.revoked_at is None for session in await db_sessions(ctx, user.id)
    )


async def test_password_cannot_match_username_or_display_name(ctx) -> None:
    user = await create_user(
        ctx.factory,
        username="Pattern123!",
        display_name="VisibleClave123!",
        password=PASSWORD,
    )
    token = await _login_android_token(ctx, "Pattern123!")

    same_username = await ctx.client.put(
        "/api/v1/auth/password",
        json={"current_password": PASSWORD, "new_password": "pattern123!"},
        headers={"Authorization": f"Bearer {token}"},
    )
    same_display = await ctx.client.put(
        "/api/v1/auth/password",
        json={"current_password": PASSWORD, "new_password": "VISIBLECLAVE123!"},
        headers={"Authorization": f"Bearer {token}"},
    )

    for response in (same_username, same_display):
        assert response.status_code == 422
        assert response.json()["code"] == "password_policy_violation"
    fresh = await db_user(ctx, "Pattern123!")
    assert verify_password(PASSWORD, fresh.password_hash)
    assert all(
        session.revoked_at is None for session in await db_sessions(ctx, user.id)
    )


async def test_change_password_updates_hash_and_revokes_all_sessions(ctx) -> None:
    user = await create_user(ctx.factory, username="happyuser", password=PASSWORD)
    first_token = await _login_android_token(ctx, "happyuser")
    login2 = await ctx.client.post(
        "/api/v1/auth/android/login",
        json={"username": "happyuser", "password": PASSWORD},
    )
    second_token = login2.json()["access_token"]
    second_refresh = login2.json()["refresh_token"]
    before = (await db_user(ctx, "happyuser")).password_hash

    response = await ctx.client.put(
        "/api/v1/auth/password",
        json={"current_password": PASSWORD, "new_password": NEW_PASSWORD},
        headers={"Authorization": f"Bearer {first_token}"},
    )

    assert response.status_code == 204
    fresh = await db_user(ctx, "happyuser")
    assert fresh.password_hash != before
    assert fresh.password_hash.startswith("$argon2id$")
    assert verify_password(NEW_PASSWORD, fresh.password_hash)
    assert not verify_password(PASSWORD, fresh.password_hash)
    assert fresh.must_change_password is False

    sessions = await db_sessions(ctx, user.id)
    assert len(sessions) == 2
    assert all(session.revoked_at is not None for session in sessions)
    for session in sessions:
        tokens = await db_tokens(ctx, session.id)
        assert tokens
        assert all(token.revoked_at is not None for token in tokens)

    for token in (first_token, second_token):
        rejected = await ctx.client.get(
            "/api/v1/packages", headers={"Authorization": f"Bearer {token}"}
        )
        assert rejected.status_code == 401
    refresh_rejected = await ctx.client.post(
        "/api/v1/auth/android/refresh", json={"refresh_token": second_refresh}
    )
    assert refresh_rejected.status_code == 401

    old_login = await ctx.client.post(
        "/api/v1/auth/android/login",
        json={"username": "happyuser", "password": PASSWORD},
    )
    assert old_login.status_code == 401
    new_login = await ctx.client.post(
        "/api/v1/auth/android/login",
        json={"username": "happyuser", "password": NEW_PASSWORD},
    )
    assert new_login.status_code == 200

    changes = await db_events(ctx, user_id=user.id, action="password_change")
    assert any(event.result == "success" for event in changes)
    revokes = await db_events(ctx, user_id=user.id, action="session_revoke")
    assert any(event.result == "success" for event in revokes)


async def test_password_change_with_cookie_requires_csrf_and_clears_cookies(
    ctx,
) -> None:
    user = await create_user(ctx.factory, username="cookiepwd", password=PASSWORD)
    login = await ctx.client.post(
        "/api/v1/auth/web/login",
        json={"username": "cookiepwd", "password": PASSWORD},
    )
    assert login.status_code == 200
    csrf = login.json()["csrf_token"]
    access = login.cookies.get("goflex_access")
    assert access

    without_csrf = await ctx.client.put(
        "/api/v1/auth/password",
        json={"current_password": PASSWORD, "new_password": NEW_PASSWORD},
    )
    assert without_csrf.status_code == 403
    assert without_csrf.json()["code"] == "csrf_invalid"
    assert verify_password(PASSWORD, (await db_user(ctx, "cookiepwd")).password_hash)

    changed = await ctx.client.put(
        "/api/v1/auth/password",
        json={"current_password": PASSWORD, "new_password": NEW_PASSWORD},
        headers={"X-CSRF-Token": csrf},
    )
    assert changed.status_code == 204
    headers = changed.headers.get_list("set-cookie")
    assert len(headers) == 2
    assert "goflex_access=" in " | ".join(headers).lower()
    revoked = await ctx.client.get(
        "/api/v1/packages", headers={"Authorization": f"Bearer {access}"}
    )
    assert revoked.status_code == 401
    assert all(
        session.revoked_at is not None for session in await db_sessions(ctx, user.id)
    )


async def test_must_change_password_restricts_capabilities(ctx) -> None:
    user = await create_user(
        ctx.factory,
        username="obligado",
        password=PASSWORD,
        must_change_password=True,
    )
    login = await ctx.client.post(
        "/api/v1/auth/android/login",
        json={"username": "obligado", "password": PASSWORD},
    )
    assert login.status_code == 200
    assert login.json()["user"]["must_change_password"] is True
    token = login.json()["access_token"]
    refresh = login.json()["refresh_token"]
    headers = {"Authorization": f"Bearer {token}"}

    denied = await ctx.client.get("/api/v1/packages", headers=headers)
    assert denied.status_code == 403
    assert denied.json()["code"] == "forbidden"
    scan_denied = await ctx.client.post(
        "/api/v1/receptions/scan", json=SCAN_PAYLOAD, headers=headers
    )
    assert scan_denied.status_code == 403
    async with ctx.factory() as session:
        packages = await session.scalar(select(func.count()).select_from(Package))
    assert packages == 0
    denials = await db_events(ctx, user_id=user.id, action="permission_denied")
    assert len(denials) >= 1
    assert all(event.result == "rejected" for event in denials)

    # Renovar sesion mientras hay cambio pendiente esta permitido (RF-051).
    refreshed = await ctx.client.post(
        "/api/v1/auth/android/refresh", json={"refresh_token": refresh}
    )
    assert refreshed.status_code == 200
    token = refreshed.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    changed = await ctx.client.put(
        "/api/v1/auth/password",
        json={"current_password": PASSWORD, "new_password": NEW_PASSWORD},
        headers=headers,
    )
    assert changed.status_code == 204
    fresh = await db_user(ctx, "obligado")
    assert fresh.must_change_password is False
    assert all(
        session.revoked_at is not None for session in await db_sessions(ctx, user.id)
    )

    new_login = await ctx.client.post(
        "/api/v1/auth/android/login",
        json={"username": "obligado", "password": NEW_PASSWORD},
    )
    assert new_login.status_code == 200
    assert new_login.json()["user"]["must_change_password"] is False
    new_token = new_login.json()["access_token"]
    allowed = await ctx.client.get(
        "/api/v1/packages", headers={"Authorization": f"Bearer {new_token}"}
    )
    assert allowed.status_code == 200


async def test_must_change_password_allows_logout(ctx) -> None:
    await create_user(
        ctx.factory,
        username="obligadologout",
        password=PASSWORD,
        must_change_password=True,
    )
    login = await ctx.client.post(
        "/api/v1/auth/android/login",
        json={"username": "obligadologout", "password": PASSWORD},
    )
    token = login.json()["access_token"]

    logout = await ctx.client.post(
        "/api/v1/auth/logout", headers={"Authorization": f"Bearer {token}"}
    )

    assert logout.status_code == 204


async def test_password_request_schema_validation(ctx) -> None:
    await create_user(ctx.factory, username="schemepwd", password=PASSWORD)
    token = await _login_android_token(ctx, "schemepwd")

    missing = await ctx.client.put(
        "/api/v1/auth/password",
        json={"new_password": NEW_PASSWORD},
        headers={"Authorization": f"Bearer {token}"},
    )
    empty_new = await ctx.client.put(
        "/api/v1/auth/password",
        json={"current_password": PASSWORD, "new_password": ""},
        headers={"Authorization": f"Bearer {token}"},
    )
    long_current = await ctx.client.put(
        "/api/v1/auth/password",
        json={"current_password": "x" * 129, "new_password": NEW_PASSWORD},
        headers={"Authorization": f"Bearer {token}"},
    )

    for response in (missing, empty_new, long_current):
        assert response.status_code == 422
        assert response.json()["code"] == "validation_error"
