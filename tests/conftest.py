"""Suite negra de QA para SPEC-001 (T-013, T-014, T-015).

Vive en `tests/` (raiz del repo) y ejercita la API HTTP publica y los servicios
de aplicacion contra una base SQLite temporal por test. No modifica codigo de
produccion. El secreto JWT es ficticio y solo existe en la base de prueba.
"""

from __future__ import annotations

import sys
import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import jwt  # noqa: E402
import pytest  # noqa: E402
from app.core.config import Settings  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.models import AuthSession, Client, Package, Reception, User  # noqa: E402
from app.db.session import build_engine, build_session_factory  # noqa: E402
from app.main import create_app  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from sqlalchemy import func, select  # noqa: E402
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker  # noqa: E402

JWT_SECRET = "qa-spec001-suite-secret-0001-ficticio"  # ficticio, solo entorno de test
JWT_ALGORITHM = "HS256"
OPERATOR_USERNAME = "qa-operator"
OPERATOR_DISPLAY_NAME = "Operadora QA Deposito"
QA_SESSION_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")


def make_token(
    username: str,
    *,
    secret: str = JWT_SECRET,
    expires_in: int = 900,
    session_id: uuid.UUID = QA_SESSION_ID,
) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": username,
        "sid": str(session_id),
        "role": "operador",
        "iat": now,
        "exp": now + timedelta(seconds=expires_in),
    }
    return jwt.encode(payload, secret, algorithm=JWT_ALGORITHM)


@dataclass(slots=True)
class QaContext:
    """Acceso a la API ASGI, la config y la base temporal del test."""

    client: AsyncClient
    settings: Settings
    factory: async_sessionmaker[AsyncSession]
    operator: User

    async def counts(self) -> dict[str, int]:
        async with self.factory() as session:
            return {
                "packages": await session.scalar(
                    select(func.count()).select_from(Package)
                )
                or 0,
                "receptions": await session.scalar(
                    select(func.count()).select_from(Reception)
                )
                or 0,
                "clients": await session.scalar(
                    select(func.count()).select_from(Client)
                )
                or 0,
            }

    async def receptions_for_tracking(self, tracking_code: str) -> list[Reception]:
        async with self.factory() as session:
            package = await session.scalar(
                select(Package).where(Package.tracking_code == tracking_code)
            )
            if package is None:
                return []
            rows = await session.scalars(
                select(Reception)
                .where(Reception.package_id == package.id)
                .order_by(Reception.occurred_at.asc(), Reception.created_at.asc())
            )
            return list(rows.all())


@pytest.fixture
async def ctx(tmp_path: Path) -> AsyncIterator[QaContext]:
    database_path = (tmp_path / "qa-goflex-test.db").as_posix()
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

    async with factory() as session:
        now = datetime.now(UTC)
        operator = User(
            username=OPERATOR_USERNAME,
            display_name=OPERATOR_DISPLAY_NAME,
            role="operador",
            password_hash="!",
        )
        session.add(operator)
        await session.flush()
        session.add(
            AuthSession(
                id=QA_SESSION_ID,
                user_id=operator.id,
                channel="android",
                csrf_token_hash=None,
                created_at=now,
                absolute_expires_at=now + timedelta(days=30),
            )
        )
        await session.commit()
        await session.refresh(operator)

    transport = ASGITransport(app=application)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield QaContext(
            client=client, settings=settings, factory=factory, operator=operator
        )

    await engine.dispose()


@pytest.fixture
def auth_headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {make_token(OPERATOR_USERNAME)}"}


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
def client_factory(ctx: QaContext):
    async def _create(**kwargs: object) -> Client:
        return await create_client(ctx.factory, **kwargs)  # type: ignore[arg-type]

    return _create
