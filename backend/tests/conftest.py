"""Fixtures compartidas: base SQLite aislada, app ASGI, operador y tokens.

SQLite se usa solo para pruebas locales; la integracion real contra
PostgreSQL 16 corre en CI con la migracion de Alembic.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.db.base import Base
from app.db.models import Client, User
from app.db.session import build_engine, build_session_factory
from app.main import create_app

JWT_SECRET = "test-secret-with-enough-length-0001"
JWT_ALGORITHM = "HS256"


@dataclass(slots=True)
class TestContext:
    client: AsyncClient
    settings: Settings
    factory: async_sessionmaker[AsyncSession]


def make_token(
    username: str,
    *,
    secret: str = JWT_SECRET,
    expires_in: int = 900,
) -> str:
    now = datetime.now(timezone.utc)
    payload = {"sub": username, "iat": now, "exp": now + timedelta(seconds=expires_in)}
    return jwt.encode(payload, secret, algorithm=JWT_ALGORITHM)


async def create_user(
    factory: async_sessionmaker[AsyncSession],
    username: str = "operator",
    display_name: str = "Operador Deposito 01",
    is_active: bool = True,
) -> User:
    async with factory() as session:
        user = User(username=username, display_name=display_name, is_active=is_active)
        session.add(user)
        await session.commit()
        await session.refresh(user)
        return user


async def create_client(
    factory: async_sessionmaker[AsyncSession],
    *,
    name: str = "Mercado Libre",
    external_id: str | None = "ML-SENDER-99887",
    client_kind: str = "regular",
) -> Client:
    async with factory() as session:
        client = Client(client_kind=client_kind, name=name, external_id=external_id)
        session.add(client)
        await session.commit()
        await session.refresh(client)
        return client


@pytest.fixture
async def ctx(tmp_path) -> AsyncIterator[TestContext]:
    database_path = (tmp_path / "goflex-test.db").as_posix()
    settings = Settings(
        database_url=f"sqlite+aiosqlite:///{database_path}",
        jwt_secret=JWT_SECRET,
        env="test",
    )
    engine = build_engine(settings.database_url)
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    factory = build_session_factory(engine)
    application = create_app(settings)
    application.state.engine = engine
    application.state.session_factory = factory

    transport = ASGITransport(app=application)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield TestContext(client=client, settings=settings, factory=factory)

    await engine.dispose()


@pytest.fixture
async def operator(ctx: TestContext) -> User:
    return await create_user(ctx.factory)


@pytest.fixture
def auth_headers(operator: User) -> dict[str, str]:
    return {"Authorization": f"Bearer {make_token(operator.username)}"}


@pytest.fixture
async def inactive_headers(ctx: TestContext) -> dict[str, str]:
    user = await create_user(
        ctx.factory, username="inactive", display_name="Operador Inactivo", is_active=False
    )
    return {"Authorization": f"Bearer {make_token(user.username)}"}


@pytest.fixture
def client_factory(ctx: TestContext):
    async def _create(**kwargs: object) -> Client:
        return await create_client(ctx.factory, **kwargs)  # type: ignore[arg-type]

    return _create


def new_uuid() -> uuid.UUID:
    return uuid.uuid4()
