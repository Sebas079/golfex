"""Token simple de desarrollo: acceso sin JWT solo en `local`/`dev`.

Protege T-018..T-020 (pruebas desde el telefono) sin debilitar staging ni
produccion: fuera de esos entornos la variable se ignora y todo exige JWT.
"""

from __future__ import annotations

from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.db.base import Base
from app.db.models import AuthSession, RefreshToken, SecurityEvent, User
from app.db.session import build_engine, build_session_factory
from app.main import create_app

JWT_SECRET = "test-secret-with-enough-length-0001"


async def _client_for(
    tmp_path, *, env: str, dev_token: str | None, role: str = "operador"
) -> AsyncIterator[
    tuple[AsyncClient, AsyncEngine, async_sessionmaker[AsyncSession]]
]:
    database_path = (tmp_path / "goflex-dev-login.db").as_posix()
    settings = Settings(
        database_url=f"sqlite+aiosqlite:///{database_path}",
        jwt_secret=JWT_SECRET,
        env=env,
        dev_access_token=dev_token,
    )
    engine = build_engine(settings.database_url)
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = build_session_factory(engine)
    async with factory() as session:
        session.add(
            User(
                username="operador",
                display_name="Operador Deposito",
                role=role,
                is_active=True,
                password_hash="!",
            )
        )
        await session.commit()

    application = create_app(settings)
    application.state.engine = engine
    application.state.session_factory = factory
    transport = ASGITransport(app=application)
    client = AsyncClient(transport=transport, base_url="http://test")
    yield client, engine, factory
    await client.aclose()
    await engine.dispose()


@pytest.fixture
async def local_client(tmp_path):
    async for client, _engine, _factory in _client_for(
        tmp_path, env="local", dev_token="1234"
    ):
        yield client


@pytest.fixture
async def production_client(tmp_path):
    async for client, _engine, _factory in _client_for(
        tmp_path, env="production", dev_token="1234"
    ):
        yield client


async def test_dev_token_authenticates_operator(local_client: AsyncClient) -> None:
    response = await local_client.get(
        "/api/v1/packages",
        headers={"Authorization": "Bearer 1234"},
    )

    assert response.status_code == 200
    assert response.json()["items"] == []


async def test_dev_token_rejected_outside_local(
    production_client: AsyncClient,
) -> None:
    response = await production_client.get(
        "/api/v1/packages",
        headers={"Authorization": "Bearer 1234"},
    )

    assert response.status_code == 401
    assert response.json()["code"] == "unauthorized"


@pytest.mark.parametrize("env", ["dev", " DEV "])
async def test_dev_token_works_in_dev_environment(tmp_path, env: str) -> None:
    async for client, _engine, _factory in _client_for(
        tmp_path, env=env, dev_token="1234"
    ):
        response = await client.get(
            "/api/v1/packages",
            headers={"Authorization": "Bearer 1234"},
        )

    assert response.status_code == 200
    assert response.json()["items"] == []


@pytest.mark.parametrize("env", ["staging", "STAGING", "test"])
async def test_dev_token_is_ignored_in_staging_and_test(tmp_path, env: str) -> None:
    async for client, _engine, _factory in _client_for(
        tmp_path, env=env, dev_token="1234"
    ):
        response = await client.get(
            "/api/v1/packages",
            headers={"Authorization": "Bearer 1234"},
        )

    assert response.status_code == 401
    assert response.json()["code"] == "unauthorized"


async def test_wrong_dev_token_is_unauthorized(local_client: AsyncClient) -> None:
    response = await local_client.get(
        "/api/v1/packages",
        headers={"Authorization": "Bearer 9999"},
    )

    assert response.status_code == 401


async def test_dev_token_effective_role_is_operador(tmp_path) -> None:
    async for client, _engine, _factory in _client_for(
        tmp_path, env="local", dev_token="1234", role="repartidor"
    ):
        response = await client.get(
            "/api/v1/packages",
            headers={"Authorization": "Bearer 1234"},
        )

    assert response.status_code == 200


async def test_dev_token_never_grants_admin_capabilities(tmp_path) -> None:
    async for client, _engine, factory in _client_for(
        tmp_path, env="local", dev_token="1234", role="admin"
    ):
        users = await client.get(
            "/api/v1/users",
            headers={"Authorization": "Bearer 1234"},
        )
        packages = await client.get(
            "/api/v1/packages",
            headers={"Authorization": "Bearer 1234"},
        )
        async with factory() as session:
            denials = (
                await session.scalars(
                    select(SecurityEvent).where(
                        SecurityEvent.action == "permission_denied"
                    )
                )
            ).all()

    assert users.status_code == 403
    assert users.json()["code"] == "forbidden"
    assert packages.status_code == 200
    assert len(denials) == 1
    assert denials[0].result == "rejected"


async def test_dev_token_does_not_emit_sessions_or_authenticate_login(
    tmp_path,
) -> None:
    async for client, _engine, factory in _client_for(
        tmp_path, env="local", dev_token="1234"
    ):
        packages = await client.get(
            "/api/v1/packages",
            headers={"Authorization": "Bearer 1234"},
        )
        logout = await client.post(
            "/api/v1/auth/logout",
            headers={"Authorization": "Bearer 1234"},
        )
        refresh = await client.post(
            "/api/v1/auth/android/refresh",
            json={"refresh_token": "1234"},
        )
        login_with_dev_token = await client.post(
            "/api/v1/auth/web/login",
            json={"username": "operador", "password": "1234"},
        )
        async with factory() as session:
            sessions = await session.scalar(
                select(func.count()).select_from(AuthSession)
            )
            tokens = await session.scalar(
                select(func.count()).select_from(RefreshToken)
            )

    assert packages.status_code == 200
    assert logout.status_code == 401
    assert refresh.status_code == 401
    assert login_with_dev_token.status_code == 401
    assert login_with_dev_token.json()["code"] == "invalid_credentials"
    assert sessions == 0
    assert tokens == 0
