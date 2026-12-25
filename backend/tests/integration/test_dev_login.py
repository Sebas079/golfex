"""Token simple de desarrollo: acceso sin JWT solo en `local`/`dev`.

Protege T-018..T-020 (pruebas desde el telefono) sin debilitar staging ni
produccion: fuera de esos entornos la variable se ignora y todo exige JWT.
"""

from __future__ import annotations

from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine

from app.core.config import Settings
from app.db.base import Base
from app.db.models import User
from app.db.session import build_engine, build_session_factory
from app.main import create_app

JWT_SECRET = "test-secret-with-enough-length-0001"


async def _client_for(
    tmp_path, *, env: str, dev_token: str | None, role: str = "operador"
) -> AsyncIterator[tuple[AsyncClient, AsyncEngine]]:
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
    yield client, engine
    await client.aclose()
    await engine.dispose()


@pytest.fixture
async def local_client(tmp_path):
    async for client, _engine in _client_for(tmp_path, env="local", dev_token="1234"):
        yield client


@pytest.fixture
async def production_client(tmp_path):
    async for client, _engine in _client_for(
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


async def test_wrong_dev_token_is_unauthorized(local_client: AsyncClient) -> None:
    response = await local_client.get(
        "/api/v1/packages",
        headers={"Authorization": "Bearer 9999"},
    )

    assert response.status_code == 401


async def test_dev_token_effective_role_is_operador(tmp_path) -> None:
    async for client, _engine in _client_for(
        tmp_path, env="local", dev_token="1234", role="repartidor"
    ):
        response = await client.get(
            "/api/v1/packages",
            headers={"Authorization": "Bearer 1234"},
        )

    assert response.status_code == 200
