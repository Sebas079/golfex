"""T-022 (QA-002): docs y OpenAPI solo en entornos `local`/`dev`."""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine

from app.core.config import Settings
from app.db.base import Base
from app.db.models import AuthSession, User
from app.db.session import build_engine, build_session_factory
from app.main import create_app

JWT_SECRET = "test-secret-with-enough-length-0001"


def _auth_headers(session_id: str, username: str = "operador") -> dict[str, str]:
    now = datetime.now(UTC)
    token = jwt.encode(
        {
            "sub": username,
            "sid": session_id,
            "role": "operador",
            "iat": now,
            "exp": now + timedelta(seconds=900),
        },
        JWT_SECRET,
        algorithm="HS256",
    )
    return {"Authorization": f"Bearer {token}"}


async def _client_for(
    tmp_path, *, env: str
) -> AsyncIterator[tuple[AsyncClient, AsyncEngine, dict[str, str]]]:
    database_path = (tmp_path / "goflex-docs-env.db").as_posix()
    settings = Settings(
        database_url=f"sqlite+aiosqlite:///{database_path}",
        jwt_secret=JWT_SECRET,
        env=env,
    )
    engine = build_engine(settings.database_url)
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = build_session_factory(engine)
    now = datetime.now(UTC)
    async with factory() as session:
        user = User(
            username="operador",
            display_name="Operador Deposito",
            is_active=True,
            password_hash="!",
        )
        session.add(user)
        await session.flush()
        auth_session = AuthSession(
            user_id=user.id,
            channel="android",
            csrf_token_hash=None,
            created_at=now,
            absolute_expires_at=now + timedelta(days=30),
        )
        session.add(auth_session)
        await session.commit()
        await session.refresh(auth_session)
        headers = _auth_headers(str(auth_session.id))

    application = create_app(settings)
    application.state.engine = engine
    application.state.session_factory = factory
    transport = ASGITransport(app=application)
    client = AsyncClient(transport=transport, base_url="http://test")
    yield client, engine, headers
    await client.aclose()
    await engine.dispose()


@pytest.mark.parametrize("env", ["local", "dev", " LOCAL "])
async def test_docs_enabled_in_local_and_dev(tmp_path, env: str) -> None:
    async for client, _engine, _headers in _client_for(tmp_path, env=env):
        docs = await client.get("/api/v1/docs")
        schema = await client.get("/api/v1/openapi.json")

    assert docs.status_code == 200
    assert schema.status_code == 200
    assert "paths" in schema.json()


@pytest.mark.parametrize("env", ["staging", "production"])
async def test_docs_disabled_outside_local_and_dev(tmp_path, env: str) -> None:
    async for client, _engine, headers in _client_for(tmp_path, env=env):
        docs = await client.get("/api/v1/docs")
        schema = await client.get("/api/v1/openapi.json")
        business = await client.get(
            "/api/v1/packages",
            headers=headers,
        )

    assert docs.status_code == 404
    assert schema.status_code == 404
    assert business.status_code == 200
    assert business.json()["items"] == []
