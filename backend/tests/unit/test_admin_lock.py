"""Serializacion de mutaciones admin: rama PostgreSQL y rama SQLite (RF-046)."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

from app.repositories.sqlalchemy import ADMIN_MUTATION_LOCK_ID, UserRepository


def _session_for(dialect_name: str) -> AsyncMock:
    session = AsyncMock()
    session.get_bind = Mock(
        return_value=SimpleNamespace(dialect=SimpleNamespace(name=dialect_name))
    )
    return session


async def test_postgresql_uses_transactional_advisory_lock() -> None:
    session = _session_for("postgresql")
    repository = UserRepository(session)

    await repository.lock_admin_mutations()

    session.execute.assert_awaited_once()
    args = session.execute.await_args.args
    assert "pg_advisory_xact_lock" in str(args[0])
    assert args[1] == {"lock_id": ADMIN_MUTATION_LOCK_ID}


async def test_sqlite_uses_noop_update_to_take_write_lock() -> None:
    session = _session_for("sqlite")
    repository = UserRepository(session)

    await repository.lock_admin_mutations()

    session.execute.assert_awaited_once()
    statement = session.execute.await_args.args[0]
    sql = str(statement).upper()
    assert "UPDATE" in sql
    assert "USERS" in sql
    assert "PG_ADVISORY" not in sql
