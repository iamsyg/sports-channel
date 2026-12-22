from fastapi import APIRouter

from app.core.config import get_settings

api_router = APIRouter(prefix="/api/v1")


@api_router.get("/foundation-ping", tags=["foundation"])
def foundation_ping() -> dict[str, object]:
    """Temporary connectivity route for 00-project-foundation verification.

    This is not the health API (feature 01-health-api) and will be removed once
    proper health endpoints are introduced.
    """
    settings = get_settings()
    return {
        "status": "ok",
        "service": settings.app_name,
        "environment": settings.app_env,
        "temporary": True,
    }
