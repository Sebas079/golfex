"""Serializacion de mutaciones de administradores (RF-046).

En SQLite el write lock global ya serializa escrituras, por lo que esta prueba
verifica el contrato extremo a extremo (siempre queda >= 1 admin activo ante
mutaciones simultaneas). La ejecucion real del advisory lock de PostgreSQL se
valida en CI con PostgreSQL (T-025/T-032) y en el unitario de `admin_lock`.
"""

from __future__ import annotations

import asyncio

from conftest import TEST_PASSWORD, create_user
from sqlalchemy import and_, func, select

from app.core.errors import LastAdminProtection
from app.db.models import User
from app.repositories.sqlalchemy import UnitOfWork
from app.services.users import deactivate_user, update_user

PASSWORD = TEST_PASSWORD


async def _create_two_admins(ctx) -> tuple[User, User]:
    first = await create_user(
        ctx.factory,
        username="admin-alpha",
        display_name="Admin Alpha",
        role="admin",
        password=PASSWORD,
    )
    second = await create_user(
        ctx.factory,
        username="admin-beta",
        display_name="Admin Beta",
        role="admin",
        password=PASSWORD,
    )
    return first, second


async def _active_admin_count(ctx) -> int:
    async with ctx.factory() as session:
        total = await session.scalar(
            select(func.count())
            .select_from(User)
            .where(and_(User.role == "admin", User.is_active.is_(True)))
        )
    return int(total or 0)


async def _demote(ctx, actor_id, target_id):
    async with ctx.factory() as session:
        return await update_user(
            UnitOfWork(session),
            actor_id=actor_id,
            user_id=target_id,
            display_name=None,
            role="operador",
        )


async def _deactivate(ctx, actor_id, target_id):
    async with ctx.factory() as session:
        return await deactivate_user(
            UnitOfWork(session),
            actor_id=actor_id,
            user_id=target_id,
        )


async def test_concurrent_mutual_demotions_keep_one_active_admin(ctx) -> None:
    first, second = await _create_two_admins(ctx)

    results = await asyncio.gather(
        _demote(ctx, first.id, second.id),
        _demote(ctx, second.id, first.id),
        return_exceptions=True,
    )

    successes = [result for result in results if not isinstance(result, Exception)]
    failures = [result for result in results if isinstance(result, Exception)]
    assert len(successes) == 1
    assert len(failures) == 1
    assert isinstance(failures[0], LastAdminProtection)
    assert await _active_admin_count(ctx) == 1


async def test_concurrent_mutual_deactivations_keep_one_active_admin(ctx) -> None:
    first, second = await _create_two_admins(ctx)

    results = await asyncio.gather(
        _deactivate(ctx, first.id, second.id),
        _deactivate(ctx, second.id, first.id),
        return_exceptions=True,
    )

    successes = [result for result in results if not isinstance(result, Exception)]
    failures = [result for result in results if isinstance(result, Exception)]
    assert len(successes) == 1
    assert len(failures) == 1
    assert isinstance(failures[0], LastAdminProtection)
    assert await _active_admin_count(ctx) == 1


async def test_concurrent_demotion_and_deactivation_keep_one_active_admin(ctx) -> None:
    first, second = await _create_two_admins(ctx)

    results = await asyncio.gather(
        _demote(ctx, second.id, first.id),
        _deactivate(ctx, first.id, second.id),
        return_exceptions=True,
    )

    successes = [result for result in results if not isinstance(result, Exception)]
    failures = [result for result in results if isinstance(result, Exception)]
    assert len(successes) == 1
    assert len(failures) == 1
    assert isinstance(failures[0], LastAdminProtection)
    assert await _active_admin_count(ctx) == 1
