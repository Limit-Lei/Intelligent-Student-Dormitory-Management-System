from fastapi import APIRouter

from app.api.routes import (
    dorm_assistant,
    dorm_transfers,
    dorms,
    items,
    knowledge,
    login,
    private,
    repairs,
    users,
    utils,
)
from app.core.config import settings

api_router = APIRouter()
api_router.include_router(login.router)
api_router.include_router(users.router)
api_router.include_router(utils.router)
api_router.include_router(items.router)
api_router.include_router(repairs.router)
api_router.include_router(dorms.router)
api_router.include_router(dorm_transfers.router)
api_router.include_router(dorm_assistant.router)
api_router.include_router(knowledge.router)


if settings.FASTAPI_ENV == "development":
    api_router.include_router(private.router)
