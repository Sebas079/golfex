"""Endpoint de busqueda de clientes (RF-009, RF-011)."""

from __future__ import annotations

from fastapi import APIRouter, Query

from app.api.deps import ClientsSearchUser, UnitOfWorkDep
from app.schemas.client import ClientPage
from app.schemas.common import Problem
from app.services.clients import search_clients

router = APIRouter(prefix="/clients", tags=["clients"])


@router.get(
    "",
    response_model=ClientPage,
    responses={422: {"model": Problem, "description": "Parametros invalidos."}},
)
async def list_clients_endpoint(
    uow: UnitOfWorkDep,
    _auth: ClientsSearchUser,
    search: str | None = Query(default=None, min_length=1, max_length=200),
    external_id: str | None = Query(default=None, min_length=1, max_length=128),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> ClientPage:
    return await search_clients(uow, search, external_id, page, page_size)
