"""Endpoints de recepcion (RF-001 a RF-008, RF-012 a RF-015)."""

from __future__ import annotations

from fastapi import APIRouter, Request, Response, status

from app.api.deps import ReceptionUser, UnitOfWorkDep
from app.db.models import User
from app.schemas.client import to_client_read
from app.schemas.common import Problem
from app.schemas.package import to_package_summary, to_user_summary
from app.schemas.reception import (
    ManualReceptionRequest,
    ReceptionResponse,
    ScanReceptionRequest,
    to_reception_response,
)
from app.services.receptions import ReceptionOutcome, manual_reception, scan_reception

router = APIRouter(prefix="/receptions", tags=["receptions"])

_PROBLEM_RESPONSES = {
    409: {"model": Problem, "description": "Conflicto de duplicado."},
    422: {"model": Problem, "description": "QR o cuerpo invalido."},
}


def _to_response(outcome: ReceptionOutcome, operator: User) -> ReceptionResponse:
    return to_reception_response(
        outcome.reception,
        to_package_summary(outcome.package),
        to_client_read(outcome.client) if outcome.client is not None else None,
        to_user_summary(operator),
    )


def _set_location(request: Request, response: Response, package_id: object) -> None:
    prefix = request.app.state.settings.api_prefix
    response.headers["Location"] = f"{prefix}/packages/{package_id}"


@router.post(
    "/scan",
    response_model=ReceptionResponse,
    status_code=status.HTTP_201_CREATED,
    responses=_PROBLEM_RESPONSES,
)
async def scan_endpoint(
    payload: ScanReceptionRequest,
    request: Request,
    response: Response,
    auth: ReceptionUser,
    uow: UnitOfWorkDep,
) -> ReceptionResponse:
    operator = auth.user
    outcome = await scan_reception(uow, operator, payload)
    if outcome.reception.duplicate_confirmed:
        response.status_code = status.HTTP_200_OK
    _set_location(request, response, outcome.package.id)
    return _to_response(outcome, operator)


@router.post(
    "/manual",
    response_model=ReceptionResponse,
    status_code=status.HTTP_201_CREATED,
    responses=_PROBLEM_RESPONSES,
)
async def manual_endpoint(
    payload: ManualReceptionRequest,
    request: Request,
    response: Response,
    auth: ReceptionUser,
    uow: UnitOfWorkDep,
) -> ReceptionResponse:
    operator = auth.user
    outcome = await manual_reception(uow, operator, payload)
    _set_location(request, response, outcome.package.id)
    return _to_response(outcome, operator)
