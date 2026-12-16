from fastapi import APIRouter

from app.routers.assistant import router as assistant_router
from app.routers.auth import router as auth_router
from app.routers.imports import router as imports_router
from app.routers.misc import router as misc_router
from app.routers.overview import router as overview_router
from app.routers.reconciliation import router as reconciliation_router
from app.routers.recovery import router as recovery_router
from app.routers.refunds import router as refunds_router
from app.routers.reports import router as reports_router
from app.routers.settings import router as settings_router
from app.routers.webhooks import router as webhooks_router

api_router = APIRouter(prefix="/api/v1")
for domain_router in (
    auth_router,
    overview_router,
    reconciliation_router,
    refunds_router,
    recovery_router,
    imports_router,
    reports_router,
    settings_router,
    assistant_router,
    misc_router,
    webhooks_router,
):
    api_router.include_router(domain_router)
