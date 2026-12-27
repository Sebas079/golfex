"""Fixtures compartidas: base SQLite aislada, app ASGI, operador y tokens.

SQLite se usa solo para pruebas locales; la integracion real contra
PostgreSQL 16 corre en CI con la migracion de Alembic.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import lru_cache

import jwt
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.core.security import (
    create_access_token,
    generate_csrf_token,
    hash_opaque_token,
    hash_password,
)
from app.db.base import Base
from app.db.models import AuthSession, Client, User, utcnow
from app.db.session import build_engine, build_session_factory
from app.main import create_app

JWT_SECRET = "test-secret-with-enough-length-0001"
JWT_ALGORITHM = "HS256"
TEST_PASSWORD = "Password123!"


@dataclass(slots=True)
class TestContext:
    client: AsyncClient
    settings: Settings
    factory: async_sessionmaker[AsyncSession]
    engine: AsyncEngine


@lru_cache(maxsize=1)
def default_password_hash() -> str:
    return hash_password(TEST_PASSWORD)


def make_token(
    username: str,
    *,
    sid: str,
    role: str = "operador",
    secret: str = JWT_SECRET,
    expires_in: int = 900,
) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": username,
        "sid": sid,
        "role": role,
        "iat": now,
        "exp": now + timedelta(seconds=expires_in),
    }
    return jwt.encode(payload, secret, algorithm=JWT_ALGORITHM)


async def create_user(
    factory: async_sessionmaker[AsyncSession],
    username: str = "operator",
    display_name: str = "Operador Deposito 01",
    is_active: bool = True,
    *,
    role: str = "operador",
    password: str | None = None,
    password_hash: str | None = None,
    must_change_password: bool = False,
) -> User:
    if password_hash is None:
        password_hash = (
            hash_password(password) if password is not None else default_password_hash()
        )
    async with factory() as session:
        user = User(
            username=username,
            display_name=display_name,
            role=role,
            password_hash=password_hash,
            must_change_password=must_change_password,
            is_active=is_active,
        )
        session.add(user)
        await session.commit()
        await session.refresh(user)
        return user


async def create_auth_session(
    factory: async_sessionmaker[AsyncSession],
    user: User,
    *,
    channel: str = "android",
    absolute_ttl: timedelta | None = None,
    revoked: bool = False,
    csrf_token: str | None = None,
) -> tuple[AuthSession, str | None]:
    """Crea una sesion de prueba valida y devuelve `(sesion, csrf_token)`."""
    now = utcnow()
    if absolute_ttl is None:
        absolute_ttl = timedelta(days=7) if channel == "web" else timedelta(days=30)
    if channel == "web":
        csrf_token = csrf_token or generate_csrf_token()
        csrf_hash: bytes | None = hash_opaque_token(csrf_token)
    else:
        csrf_token = None
        csrf_hash = None
    async with factory() as session:
        auth_session = AuthSession(
            user_id=user.id,
            channel=channel,
            csrf_token_hash=csrf_hash,
            created_at=now,
            absolute_expires_at=now + absolute_ttl,
            revoked_at=now if revoked else None,
        )
        session.add(auth_session)
        await session.commit()
        await session.refresh(auth_session)
        return auth_session, csrf_token


async def bearer_headers(
    ctx: TestContext,
    user: User,
    *,
    channel: str = "android",
    expires_in: int = 900,
) -> dict[str, str]:
    auth_session, _csrf = await create_auth_session(ctx.factory, user, channel=channel)
    token = create_access_token(
        user=user,
        session_id=auth_session.id,
        expires_at=datetime.now(UTC) + timedelta(seconds=expires_in),
        settings=ctx.settings,
    )
    return {"Authorization": f"Bearer {token}"}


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
    async with AsyncClient(transport=transport, base_url="https://test") as client:
        yield TestContext(
            client=client, settings=settings, factory=factory, engine=engine
        )

    await engine.dispose()


@pytest.fixture
async def operator(ctx: TestContext) -> User:
    return await create_user(ctx.factory)


@pytest.fixture
async def auth_headers(ctx: TestContext, operator: User) -> dict[str, str]:
    return await bearer_headers(ctx, operator)


@pytest.fixture
async def inactive_headers(ctx: TestContext) -> dict[str, str]:
    user = await create_user(
        ctx.factory,
        username="inactive",
        display_name="Operador Inactivo",
        is_active=False,
    )
    return await bearer_headers(ctx, user)


@pytest.fixture
def client_factory(ctx: TestContext):
    async def _create(**kwargs: object) -> Client:
        return await create_client(ctx.factory, **kwargs)  # type: ignore[arg-type]

    return _create


def new_uuid() -> uuid.UUID:
    return uuid.uuid4()
