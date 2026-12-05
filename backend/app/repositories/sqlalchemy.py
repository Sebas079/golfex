"""Repositorios SQLAlchemy y unidad de trabajo transaccional.

Un servicio abre un `UnitOfWork`, ejecuta una o mas operaciones y decide cuando
hacer `commit`. Las lecturas son explicitas: sin relaciones ORM perezosas.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence

from sqlalchemy import Select, and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Client, Package, Reception, User
from app.repositories.base import Repository


class UserRepository(Repository):
    async def get(self, user_id: uuid.UUID) -> User | None:
        return await self.session.get(User, user_id)

    async def get_by_username(self, username: str) -> User | None:
        return await self.session.scalar(select(User).where(User.username == username))

    async def get_many(self, user_ids: set[uuid.UUID]) -> dict[uuid.UUID, User]:
        if not user_ids:
            return {}
        rows = await self.session.scalars(select(User).where(User.id.in_(user_ids)))
        return {user.id: user for user in rows}


class ClientRepository(Repository):
    async def get(self, client_id: uuid.UUID) -> Client | None:
        return await self.session.get(Client, client_id)

    async def get_by_external_id(self, external_id: str) -> Client | None:
        return await self.session.scalar(
            select(Client).where(Client.external_id == external_id)
        )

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
            conditions.append(
                or_(Client.name.ilike(pattern), Client.external_id.ilike(pattern))
            )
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

    async def commit(self) -> None:
        await self.session.commit()

    async def rollback(self) -> None:
        await self.session.rollback()
