"""The FastAPI application."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncGenerator, Callable
from contextlib import asynccontextmanager, suppress

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy import text

from app.admin.router import router as admin_router
from app.channels.telegram import router as telegram_router
from app.channels.web import router as web_router
from app.container import Container, build_container
from app.core.config import Settings, get_settings
from app.core.deps import get_container
from app.core.errors import AppError, install_error_handlers
from app.core.logging import configure_logging
from app.core.middleware import RequestContextMiddleware
from app.dialogue.replies import GREETING

log = logging.getLogger(__name__)
VERSION = "0.1.0"


class Health(BaseModel):
    status: str
    version: str
    llm: str
    crm: str
    crm_label: str
    greeting: str
    telegram: bool


def create_app(
    settings: Settings | None = None,
    container_factory: Callable[[Settings], Container] | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)
    factory = container_factory or build_container

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
        container = factory(settings)
        app.state.container = container
        stop = asyncio.Event()
        task = asyncio.create_task(container.worker.run(stop)) if container.runs_worker else None
        log.info("startup", extra={"llm": container.llm_name, "crm": container.crm.provider})
        try:
            yield
        finally:
            stop.set()
            if task:
                container.worker.kick()
                task.cancel()
                with suppress(asyncio.CancelledError):
                    await task
            await container.worker.close()
            await container.close()

    production = settings.environment == "production"
    app = FastAPI(
        title="Parley API",
        version=VERSION,
        description="A lead-qualifying agent that writes the result into the CRM.",
        lifespan=lifespan,
        docs_url=None if production else "/docs",
        redoc_url=None,
    )
    install_error_handlers(app)
    # Added first so it runs inside CORS: its 413 and 411 replies still get CORS headers.
    app.add_middleware(RequestContextMiddleware, production=production)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "X-Conversation-Token", "X-Request-ID"],
        expose_headers=["X-Request-ID", "Retry-After"],
        allow_credentials=False,
        max_age=600,
    )

    @app.get("/healthz", response_model=Health, tags=["health"])
    async def healthz(container: Container = Depends(get_container)) -> Health:
        return Health(
            status="ok",
            version=VERSION,
            llm=container.llm_name,
            crm=container.crm.provider,
            crm_label=container.crm.label,
            greeting=GREETING,
            telegram=container.telegram is not None,
        )

    @app.get("/readyz", tags=["health"])
    async def readyz(container: Container = Depends(get_container)) -> dict[str, str]:
        try:
            async with container.sessions() as session:
                await session.execute(text("SELECT 1"))
        except Exception as error:  # any database failure means "not ready"
            raise AppError(503, "not_ready", "The database is not reachable.") from error
        return {"status": "ready"}

    @app.get("/", include_in_schema=False)
    async def root() -> dict[str, str]:
        return {"name": "Parley API", "health": "/healthz"}

    app.include_router(web_router)
    app.include_router(telegram_router)
    app.include_router(admin_router)
    return app
