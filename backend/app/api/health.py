from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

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
