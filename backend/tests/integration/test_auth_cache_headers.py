"""Cabeceras anti-cache en respuestas con tokens, CSRF o credenciales (SPEC-006)."""

from __future__ import annotations

from conftest import TEST_PASSWORD, bearer_headers, create_user
from httpx import Response

PASSWORD = TEST_PASSWORD
NEW_PASSWORD = "NuevaClaveCache456!"


def _assert_no_store(response: Response) -> None:
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["pragma"] == "no-cache"


async def test_auth_token_and_csrf_responses_are_not_cacheable(ctx) -> None:
    await create_user(ctx.factory, username="cacheuser", password=PASSWORD)

    web_login = await ctx.client.post(
        "/api/v1/auth/web/login",
        json={"username": "cacheuser", "password": PASSWORD},
    )
    assert web_login.status_code == 200
    _assert_no_store(web_login)
    csrf = web_login.json()["csrf_token"]

    web_refresh = await ctx.client.post("/api/v1/auth/web/refresh", headers={"X-CSRF-Token": csrf})
    assert web_refresh.status_code == 200
    _assert_no_store(web_refresh)

    android_login = await ctx.client.post(
        "/api/v1/auth/android/login",
        json={"username": "cacheuser", "password": PASSWORD},
    )
    assert android_login.status_code == 200
    _assert_no_store(android_login)
    access = android_login.json()["access_token"]
    refresh_token = android_login.json()["refresh_token"]

    android_refresh = await ctx.client.post(
        "/api/v1/auth/android/refresh",
        json={"refresh_token": refresh_token},
    )
    assert android_refresh.status_code == 200
    _assert_no_store(android_refresh)

    logout = await ctx.client.post(
        "/api/v1/auth/logout",
        headers={"Authorization": f"Bearer {access}"},
    )
    assert logout.status_code == 204
    _assert_no_store(logout)

    fresh_login = await ctx.client.post(
        "/api/v1/auth/android/login",
        json={"username": "cacheuser", "password": PASSWORD},
    )
    assert fresh_login.status_code == 200
    changed = await ctx.client.put(
        "/api/v1/auth/password",
        json={"current_password": PASSWORD, "new_password": NEW_PASSWORD},
        headers={"Authorization": f"Bearer {fresh_login.json()['access_token']}"},
    )
    assert changed.status_code == 204
    _assert_no_store(changed)


async def test_admin_password_reset_response_is_not_cacheable(ctx) -> None:
    admin = await create_user(
        ctx.factory,
        username="cache-admin",
        display_name="Cache Admin",
        role="admin",
        password=PASSWORD,
    )
    target = await create_user(
        ctx.factory,
        username="cache-target",
        display_name="Cache Target",
        role="operador",
        password=PASSWORD,
    )
    headers = await bearer_headers(ctx, admin)

    reset = await ctx.client.post(
        f"/api/v1/users/{target.id}/reset-password",
        json={"temporary_password": "TemporalCache1!"},
        headers=headers,
    )
    assert reset.status_code == 200
    _assert_no_store(reset)
