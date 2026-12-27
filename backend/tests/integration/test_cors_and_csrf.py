"""Allowlist CORS explícita y CSRF con cookie en gestión de usuarios (T-011)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import pytest
from auth_helpers import db_sessions, db_user
from conftest import TEST_PASSWORD, create_user
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select

from app.db.models import User
from app.main import create_app

PASSWORD = TEST_PASSWORD
TEMP_PASSWORD = "Temporal123!"
ALLOWED_ORIGIN = "https://portal.example"


@asynccontextmanager
async def _cors_client(ctx, *, allowed_origins: str) -> AsyncIterator[AsyncClient]:
    settings = ctx.settings.model_copy(update={"cors_allowed_origins": allowed_origins})
    application = create_app(settings)
    application.state.engine = ctx.engine
    application.state.session_factory = ctx.factory
    transport = ASGITransport(app=application)
    async with AsyncClient(transport=transport, base_url="https://test") as client:
        yield client


async def test_allowed_origin_receives_cors_headers(ctx, auth_headers) -> None:
    async with _cors_client(ctx, allowed_origins=ALLOWED_ORIGIN) as client:
        response = await client.get(
            "/api/v1/packages",
            headers={"Origin": ALLOWED_ORIGIN, **auth_headers},
        )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == ALLOWED_ORIGIN
    assert response.headers["access-control-allow-credentials"] == "true"
    assert "origin" in response.headers["vary"].lower()


async def test_allowed_origin_preflight_is_answered(ctx) -> None:
    async with _cors_client(ctx, allowed_origins=ALLOWED_ORIGIN) as client:
        response = await client.options(
            "/api/v1/auth/web/login",
            headers={
                "Origin": ALLOWED_ORIGIN,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "Content-Type, X-CSRF-Token",
            },
        )

    assert response.status_code == 204
    assert response.headers["access-control-allow-origin"] == ALLOWED_ORIGIN
    assert response.headers["access-control-allow-credentials"] == "true"
    assert "POST" in response.headers["access-control-allow-methods"]
    assert "X-CSRF-Token" in response.headers["access-control-allow-headers"]
    assert response.headers["access-control-max-age"] == "600"


@pytest.mark.parametrize(
    ("allowed", "origin"),
    [
        ("", ALLOWED_ORIGIN),
        (ALLOWED_ORIGIN, "https://evil.example"),
        ("*", "https://evil.example"),
    ],
)
async def test_origin_outside_allowlist_is_rejected_without_cors(
    ctx, auth_headers, allowed: str, origin: str
) -> None:
    async with _cors_client(ctx, allowed_origins=allowed) as client:
        response = await client.get(
            "/api/v1/packages",
            headers={"Origin": origin, **auth_headers},
        )

    assert response.status_code == 403
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.json()["code"] == "forbidden"
    assert "access-control-allow-origin" not in response.headers
    assert "access-control-allow-credentials" not in response.headers
    assert "origin" in response.headers["vary"].lower()


async def test_same_origin_request_is_not_blocked_by_cors_allowlist(ctx, auth_headers) -> None:
    async with _cors_client(ctx, allowed_origins="") as client:
        response = await client.get(
            "/api/v1/packages",
            headers={"Origin": "https://test", **auth_headers},
        )

    assert response.status_code == 200
    assert "access-control-allow-origin" not in response.headers


async def test_preflight_from_denied_origin_gets_no_cors_access(ctx) -> None:
    async with _cors_client(ctx, allowed_origins=ALLOWED_ORIGIN) as client:
        response = await client.options(
            "/api/v1/auth/web/login",
            headers={
                "Origin": "https://evil.example",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "Content-Type",
            },
        )

    assert response.status_code == 403
    assert "access-control-allow-origin" not in response.headers
    assert "access-control-allow-methods" not in response.headers


async def test_cookie_auth_requires_csrf_for_users_and_reset(ctx) -> None:
    admin = await create_user(
        ctx.factory,
        username="cookie-admin",
        display_name="Cookie Admin",
        role="admin",
        password=PASSWORD,
    )
    target = await create_user(
        ctx.factory,
        username="cookie-target",
        display_name="Cookie Target",
        role="operador",
        password=PASSWORD,
    )
    login = await ctx.client.post(
        "/api/v1/auth/web/login",
        json={"username": admin.username, "password": PASSWORD},
    )
    assert login.status_code == 200
    csrf = login.json()["csrf_token"]
    target_before = await db_user(ctx, target.username)

    create_payload = {
        "username": "cookie-new",
        "display_name": "Cookie New",
        "role": "operador",
        "initial_password": PASSWORD,
    }
    no_csrf = await ctx.client.post("/api/v1/users", json=create_payload)
    wrong_csrf = await ctx.client.post(
        "/api/v1/users",
        json=create_payload,
        headers={"X-CSRF-Token": "token-invalido"},
    )
    for response in (no_csrf, wrong_csrf):
        assert response.status_code == 403
        assert response.json()["code"] == "csrf_invalid"

    async with ctx.factory() as session:
        total_users = await session.scalar(select(func.count()).select_from(User))
    assert total_users == 2

    denied_reset = await ctx.client.post(
        f"/api/v1/users/{target.id}/reset-password",
        json={"temporary_password": TEMP_PASSWORD},
    )
    assert denied_reset.status_code == 403
    assert denied_reset.json()["code"] == "csrf_invalid"
    target_after_denial = await db_user(ctx, target.username)
    assert target_after_denial.password_hash == target_before.password_hash
    assert target_after_denial.must_change_password is False
    assert await db_sessions(ctx, target.id) == []

    created = await ctx.client.post(
        "/api/v1/users",
        json=create_payload,
        headers={"X-CSRF-Token": csrf},
    )
    assert created.status_code == 201
    assert created.json()["username"] == "cookie-new"

    reset = await ctx.client.post(
        f"/api/v1/users/{target.id}/reset-password",
        json={"temporary_password": TEMP_PASSWORD},
        headers={"X-CSRF-Token": csrf},
    )
    assert reset.status_code == 200
    target_after_reset = await db_user(ctx, target.username)
    assert target_after_reset.password_hash != target_before.password_hash
    assert target_after_reset.must_change_password is True
