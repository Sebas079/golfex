"""Límite de 30 intentos de login por minuto y por IP (SPEC-006 T-014)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from conftest import TEST_PASSWORD, create_user
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select

from app.db.models import AuthSession
from app.main import create_app

PASSWORD = TEST_PASSWORD


@asynccontextmanager
async def _client_from_ip(app, ip: str) -> AsyncIterator[AsyncClient]:
    transport = ASGITransport(app=app, client=(ip, 1234))
    async with AsyncClient(transport=transport, base_url="https://test") as client:
        yield client


async def test_rate_limit_rejects_31st_attempt_per_ip_without_affecting_other_ip(
    ctx,
) -> None:
    await create_user(ctx.factory, username="rate-user", password=PASSWORD)
    application = create_app(ctx.settings)
    application.state.engine = ctx.engine
    application.state.session_factory = ctx.factory

    async with (
        _client_from_ip(application, "203.0.113.10") as limited,
        _client_from_ip(application, "203.0.113.20") as other,
    ):
        for _ in range(30):
            attempt = await limited.post(
                "/api/v1/auth/android/login",
                json={"username": "fantasma", "password": "MalaClave123!"},
            )
            assert attempt.status_code == 401
            assert attempt.json()["code"] == "invalid_credentials"

        blocked = await limited.post(
            "/api/v1/auth/android/login",
            json={"username": "rate-user", "password": PASSWORD},
        )
        web_blocked = await limited.post(
            "/api/v1/auth/web/login",
            json={"username": "rate-user", "password": PASSWORD},
        )
        allowed = await other.post(
            "/api/v1/auth/android/login",
            json={"username": "rate-user", "password": PASSWORD},
        )

    for response in (blocked, web_blocked):
        assert response.status_code == 429
        assert response.headers["content-type"].startswith("application/problem+json")
        body = response.json()
        assert body["type"] == "https://goflex.local/problems/rate-limited"
        assert body["title"] == "Demasiados intentos"
        assert body["status"] == 429
        assert body["code"] == "rate_limited"
        assert body["detail"] == ("Se excedió el límite de intentos. Intente nuevamente más tarde.")
        assert body["instance"] == response.request.url.path

    assert allowed.status_code == 200
    assert allowed.json()["user"]["username"] == "rate-user"

    async with ctx.factory() as session:
        sessions = await session.scalar(select(func.count()).select_from(AuthSession))
    assert sessions == 1
