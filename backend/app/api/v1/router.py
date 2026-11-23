"""Router versionado /api/v1."""

from fastapi import APIRouter

from app.api.v1 import clients, packages, receptions

router = APIRouter()
router.include_router(receptions.router)
router.include_router(clients.router)
router.include_router(packages.router)
