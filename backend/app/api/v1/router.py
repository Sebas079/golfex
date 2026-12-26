"""Router versionado /api/v1."""

from fastapi import APIRouter

from app.api.v1 import auth, clients, packages, receptions, users

router = APIRouter()
router.include_router(auth.router)
router.include_router(receptions.router)
router.include_router(clients.router)
router.include_router(packages.router)
router.include_router(users.router)
