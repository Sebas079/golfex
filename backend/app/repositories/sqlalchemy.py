"""Repositorios SQLAlchemy y unidad de trabajo transaccional.

Un servicio abre un `UnitOfWork`, ejecuta una o mas operaciones y decide cuando
hacer `commit`. Las lecturas son explicitas: sin relaciones ORM perezosas.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import datetime
from typing import Any, cast

from sqlalchemy import Select, and_, func, or_, select, text, update
from sqlalchemy.engine import CursorResult
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    AuthSession,
    Client,
    Package,
    Reception,
    RefreshToken,
    SecurityEvent,
    User,
)
from app.repositories.base import Repository

# Clave constante del advisory lock transaccional que serializa mutaciones de
# administradores en PostgreSQL (dentro del rango bigint).
ADMIN_MUTATION_LOCK_ID = 0x606F666C6578


class UserRepository(Repository):
    async def get(self, user_id: uuid.UUID) -> User | None:
        return await self.session.get(User, user_id)

    async def get_by_username(self, username: str) -> User | None:
        return await self.session.scalar(select(User).where(User.username == username))

    async def get_by_normalized_username(self, username_normalized: str) -> User | None:
        return await self.session.scalar(
            select(User).where(User.username_normalized == username_normalized)
        )

    async def lock_for_update(self, user_id: uuid.UUID) -> User | None:
        """Bloquea la fila del usuario antes de contar intentos (RF-028).

        El `UPDATE` sin cambios es la primera sentencia de la transaccion: en
        PostgreSQL toma el row lock y en SQLite toma el write lock, de modo que
        intentos concurrentes se serializan sin depender de `FOR UPDATE`.
        """
        await self.session.execute(
            update(User)
            .where(User.id == user_id)
            .values(failed_attempts=User.failed_attempts, updated_at=User.updated_at)
            .execution_options(synchronize_session=False)
        )
        return await self.session.scalar(
            select(User).where(User.id == user_id).execution_options(populate_existing=True)
        )

    async def lock_admin_mutations(self) -> None:
        """Serializa mutaciones de rol/estado de administradores (RF-046).

        Evita la carrera check-then-act de la protección del último admin en
        PostgreSQL mediante `pg_advisory_xact_lock` (se libera al commit o
        rollback). En SQLite se toma el write lock global con un `UPDATE`
        no-op sobre las filas admin, compatible con el resto de la suite.
        Debe invocarse como primera sentencia de la transacción de mutación.
        """
        bind = self.session.get_bind()
        dialect_name = bind.dialect.name if bind is not None else ""
        if dialect_name == "postgresql":
            await self.session.execute(
                text("SELECT pg_advisory_xact_lock(:lock_id)"),
                {"lock_id": ADMIN_MUTATION_LOCK_ID},
            )
            return
        await self.session.execute(
            update(User)
            .where(User.role == "admin")
            .values(updated_at=User.updated_at)
            .execution_options(synchronize_session=False)
        )

    async def get_many(self, user_ids: set[uuid.UUID]) -> dict[uuid.UUID, User]:
        if not user_ids:
            return {}
        rows = await self.session.scalars(select(User).where(User.id.in_(user_ids)))
        return {user.id: user for user in rows}

    def add(self, user: User) -> None:
        self.session.add(user)

    async def list(
        self,
        *,
        search: str | None,
        role: str | None,
        is_active: bool | None,
        offset: int,
        limit: int,
    ) -> tuple[Sequence[User], int]:
        conditions = []
        if search:
            pattern = f"%{search}%"
            conditions.append(or_(User.username.ilike(pattern), User.display_name.ilike(pattern)))
        if role is not None:
            conditions.append(User.role == role)
        if is_active is not None:
            conditions.append(User.is_active.is_(is_active))

        stmt: Select[tuple[User]] = select(User)
        count_stmt = select(func.count()).select_from(User)
        if conditions:
            predicate = and_(*conditions)
            stmt = stmt.where(predicate)
            count_stmt = count_stmt.where(predicate)

        total = await self.session.scalar(count_stmt) or 0
        rows = await self.session.scalars(
            stmt.order_by(User.username_normalized, User.id).offset(offset).limit(limit)
        )
        return rows.all(), int(total)

    async def count_active_admins(self, *, exclude_id: uuid.UUID | None = None) -> int:
        conditions = [User.role == "admin", User.is_active.is_(True)]
        if exclude_id is not None:
            conditions.append(User.id != exclude_id)
        total = await self.session.scalar(
            select(func.count()).select_from(User).where(and_(*conditions))
        )
        return int(total or 0)


class AuthSessionRepository(Repository):
    def add(self, auth_session: AuthSession) -> None:
        self.session.add(auth_session)

    async def get(self, session_id: uuid.UUID) -> AuthSession | None:
        return await self.session.get(AuthSession, session_id)

    async def revoke(self, session_id: uuid.UUID, revoked_at: datetime) -> bool:
        result = cast(
            CursorResult[Any],
            await self.session.execute(
                update(AuthSession)
                .where(AuthSession.id == session_id, AuthSession.revoked_at.is_(None))
                .values(revoked_at=revoked_at)
                .execution_options(synchronize_session=False)
            ),
        )
        return result.rowcount == 1

    async def revoke_all_for_user(self, user_id: uuid.UUID, revoked_at: datetime) -> int:
        result = cast(
            CursorResult[Any],
            await self.session.execute(
                update(AuthSession)
                .where(
                    AuthSession.user_id == user_id,
                    AuthSession.revoked_at.is_(None),
                )
                .values(revoked_at=revoked_at)
                .execution_options(synchronize_session=False)
            ),
        )
        return int(result.rowcount or 0)


class RefreshTokenRepository(Repository):
    def add(self, refresh_token: RefreshToken) -> None:
        self.session.add(refresh_token)

    async def get(self, token_id: uuid.UUID) -> RefreshToken | None:
        return await self.session.get(RefreshToken, token_id)

    async def get_by_hash(self, token_hash: bytes) -> RefreshToken | None:
        return await self.session.scalar(
            select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        )

    async def consume(self, token_id: uuid.UUID, used_at: datetime) -> bool:
        """Marca el token como usado solo si sigue vigente (RF-010, RF-012)."""
        result = cast(
            CursorResult[Any],
            await self.session.execute(
                update(RefreshToken)
                .where(
                    RefreshToken.id == token_id,
                    RefreshToken.used_at.is_(None),
                    RefreshToken.revoked_at.is_(None),
                )
                .values(used_at=used_at)
                .execution_options(synchronize_session=False)
            ),
        )
        return result.rowcount == 1

    async def set_replaced_by(self, token_id: uuid.UUID, new_token_id: uuid.UUID) -> None:
        await self.session.execute(
            update(RefreshToken)
            .where(RefreshToken.id == token_id)
            .values(replaced_by_id=new_token_id)
            .execution_options(synchronize_session=False)
        )

    async def revoke_all_for_session(self, session_id: uuid.UUID, revoked_at: datetime) -> None:
        await self.session.execute(
            update(RefreshToken)
            .where(
                RefreshToken.session_id == session_id,
                RefreshToken.revoked_at.is_(None),
            )
            .values(revoked_at=revoked_at)
            .execution_options(synchronize_session=False)
        )

    async def revoke_all_for_user(self, user_id: uuid.UUID, revoked_at: datetime) -> None:
        session_ids = select(AuthSession.id).where(AuthSession.user_id == user_id)
        await self.session.execute(
            update(RefreshToken)
            .where(
                RefreshToken.session_id.in_(session_ids),
                RefreshToken.revoked_at.is_(None),
            )
            .values(revoked_at=revoked_at)
            .execution_options(synchronize_session=False)
        )


class SecurityEventRepository(Repository):
    def add(self, event: SecurityEvent) -> None:
        self.session.add(event)


class ClientRepository(Repository):
    async def get(self, client_id: uuid.UUID) -> Client | None:
        return await self.session.get(Client, client_id)

    async def get_by_external_id(self, external_id: str) -> Client | None:
        return await self.session.scalar(select(Client).where(Client.external_id == external_id))

    async def get_generic(self) -> Client | None:
        return await self.session.scalar(select(Client).where(Client.client_kind == "generic"))

    async def search(
        self,
        search: str | None,
        external_id: str | None,
        offset: int,
        limit: int,
    ) -> tuple[Sequence[Client], int]:
        conditions = []
        if search:
            pattern = f"%{search}%"
            conditions.append(or_(Client.name.ilike(pattern), Client.external_id.ilike(pattern)))
        if external_id:
            conditions.append(Client.external_id == external_id)

        stmt: Select[tuple[Client]] = select(Client)
        count_stmt = select(func.count()).select_from(Client)
        if conditions:
            predicate = and_(*conditions)
            stmt = stmt.where(predicate)
            count_stmt = count_stmt.where(predicate)

        total = await self.session.scalar(count_stmt) or 0
        rows = await self.session.scalars(
            stmt.order_by(Client.name, Client.id).offset(offset).limit(limit)
        )
        return rows.all(), total

    def add(self, client: Client) -> None:
        self.session.add(client)


class PackageRepository(Repository):
    async def get(self, package_id: uuid.UUID) -> Package | None:
        return await self.session.get(Package, package_id)

    async def get_by_tracking_or_ml(self, code: str) -> Package | None:
        return await self.session.scalar(
            select(Package)
            .where(or_(Package.tracking_code == code, Package.ml_id == code))
            .limit(1)
        )

    async def list(
        self, tracking_code: str | None, offset: int, limit: int
    ) -> tuple[Sequence[Package], int]:
        stmt: Select[tuple[Package]] = select(Package)
        count_stmt = select(func.count()).select_from(Package)
        if tracking_code:
            stmt = stmt.where(Package.tracking_code == tracking_code)
            count_stmt = count_stmt.where(Package.tracking_code == tracking_code)

        total = await self.session.scalar(count_stmt) or 0
        rows = await self.session.scalars(
            stmt.order_by(Package.created_at.desc(), Package.id).offset(offset).limit(limit)
        )
        return rows.all(), total

    def add(self, package: Package) -> None:
        self.session.add(package)


class ReceptionRepository(Repository):
    async def latest_for_package(self, package_id: uuid.UUID) -> Reception | None:
        return await self.session.scalar(
            select(Reception)
            .where(Reception.package_id == package_id)
            .order_by(Reception.occurred_at.desc(), Reception.created_at.desc())
            .limit(1)
        )

    async def list_for_package(self, package_id: uuid.UUID) -> Sequence[Reception]:
        rows = await self.session.scalars(
            select(Reception)
            .where(Reception.package_id == package_id)
            .order_by(Reception.occurred_at.asc(), Reception.created_at.asc())
        )
        return rows.all()

    def add(self, reception: Reception) -> None:
        self.session.add(reception)


class UnitOfWork:
    """Agrupa repositorios sobre una misma sesion y transaccion."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.users = UserRepository(session)
        self.clients = ClientRepository(session)
        self.packages = PackageRepository(session)
        self.receptions = ReceptionRepository(session)
        self.auth_sessions = AuthSessionRepository(session)
        self.refresh_tokens = RefreshTokenRepository(session)
        self.security_events = SecurityEventRepository(session)

    async def commit(self) -> None:
        await self.session.commit()

    async def rollback(self) -> None:
        await self.session.rollback()
