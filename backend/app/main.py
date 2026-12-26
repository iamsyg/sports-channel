import logging
import re
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.exc import SQLAlchemyError

from app.api.ask_match import ask_match_router
from app.api.auth import auth_router
from app.api.balls import balls_router
from app.api.chat import chat_router
from app.api.health import health_router
from app.api.leaderboard import leaderboard_router
from app.api.live import live_router
from app.api.matches import matches_router
from app.api.predictions import predictions_router
from app.api.router import api_router
from app.api.scoreboard import scoreboard_router
from app.api.simulation import simulation_router
from app.core.config import get_settings
from app.core.logging import configure_logging, request_id_context
from app.db.session import get_session_factory
from app.services.ball_commentary_worker import ball_commentary_worker
from app.services.demo_simulator import demo_simulator
from app.services.match_service import seed_demo_match

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    logger.info(
        "Starting application",
        extra={"app_name": settings.app_name, "environment": settings.app_env},
    )
    database_ready = False
    try:
        with get_session_factory()() as db:
            seed_demo_match(db)
        database_ready = True
    except SQLAlchemyError:
        logger.warning("Demo match seed unavailable; check database and migrations")

    if database_ready:
        await ball_commentary_worker.start(application, get_session_factory())
        await demo_simulator.start(application)
    try:
        yield
    finally:
        await demo_simulator.stop(application)
        await ball_commentary_worker.stop(application)
        logger.info("Shutting down application")


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)

    application = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        lifespan=lifespan,
    )

    @application.middleware("http")
    async def correlate_request(request, call_next):
        supplied_id = request.headers.get("X-Request-ID", "")
        request_id = (
            supplied_id if re.fullmatch(r"[A-Za-z0-9._-]{1,64}", supplied_id) else uuid4().hex
        )
        token = request_id_context.set(request_id)
        started = time.perf_counter()
        try:
            response = await call_next(request)
            response.headers["X-Request-ID"] = request_id
            logger.info(
                "HTTP request completed",
                extra={
                    "request_id": request_id,
                    "method": request.method,
                    "path": request.url.path,
                    "status_code": response.status_code,
                    "duration_ms": round((time.perf_counter() - started) * 1000, 2),
                },
            )
            return response
        finally:
            request_id_context.reset(token)

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.include_router(scoreboard_router)
    application.include_router(ask_match_router)
    application.include_router(simulation_router)
    application.include_router(balls_router)
    application.include_router(chat_router)
    application.include_router(matches_router)
    application.include_router(predictions_router)
    application.include_router(leaderboard_router)
    application.include_router(health_router)
    application.include_router(auth_router)
    application.include_router(api_router)
    application.include_router(live_router)
    return application


app = create_app()
