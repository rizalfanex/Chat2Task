from app.routers.dashboard import router as dashboard_router
from app.routers.health import router as health_router
from app.routers.tasks import router as tasks_router
from app.routers.webhook import router as webhook_router

__all__ = ["dashboard_router", "health_router", "tasks_router", "webhook_router"]
