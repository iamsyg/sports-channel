from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from app.services.live_connection_manager import live_connection_manager
from app.services.runtime_metrics import runtime_metrics

health_router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"


@health_router.get("/api/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    """Service liveness endpoint matching the exact contract {"status": "ok"}.

    Intentionally independent of optional AI services and does not expose
    internal infrastructure details or secrets.
    """
    return HealthResponse(status="ok")


@health_router.get("/api/health/metrics")
def read_runtime_metrics() -> dict[str, int | float]:
    metrics = runtime_metrics.snapshot()
    metrics["live_connections"] = live_connection_manager.connection_count
    return metrics
