"""Composition root: builds the FastAPI app (AD-21).

Uvicorn runs `make_app` with `--factory`, so settings are read when the process
starts, never at import. Migrations run before the app starts, from the
entrypoint (`python -m app.cli schema upgrade`), never here (AD-3).

Every content version is loaded and checked here, before the app exists, so a
broken content file stops startup (AD-7). Tests pass their own `content`.
"""

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.features.account.api import build_account_router
from app.features.account.email import pick_sender
from app.features.account.reset_api import build_reset_router
from app.features.account.sessions_api import build_session_router
from app.features.credit.api import build_router as build_credit_router
from app.registry import build_kernel
from app.settings import Settings, get_settings
from app.shared.api.disclosures import build_disclosure_router
from app.shared.api.errors import install_error_handlers
from app.shared.api.game import build_game_router, game_request_schemas
from app.shared.api.health import build_health_router
from app.shared.api.logging import configure_logging
from app.shared.api.middleware import AccessMiddleware
from app.shared.api.schema import add_component_schemas, install_schema_routes
from app.shared.content.loader import ContentLoadError, load_content
from app.shared.content.paths import CONTENT_ROOT
from app.shared.engine.content_model import ContentSet
from app.shared.engine.kernel import Kernel
from app.shared.jobs.runner import job_loop
from app.shared.persistence.db import create_app_engine, create_sessionmaker
from app.shared.persistence.game import start_versions

API_TITLE = "LifeMode API"
API_VERSION = "0.1.0"

logger = logging.getLogger("app.content")


def _load_content(kernel: Kernel) -> ContentSet:
    try:
        return load_content(CONTENT_ROOT, kernel.effect_table)
    except ContentLoadError as exc:
        for error in exc.errors:
            logger.error("content error", extra={"error": error})
        raise


def create_app(
    kernel: Kernel, settings: Settings | None = None, content: ContentSet | None = None
) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)
    content = content if content is not None else _load_content(kernel)
    # The versions a start pins, resolved once here so a content set without a play
    # library fails now. Only `cli openapi` passes an empty set; its game routes 500.
    if content.libraries and start_versions(content, settings) is None:
        raise RuntimeError("the content has no play library a new playthrough could pin")
    engine = create_app_engine(settings.database_url, settings.db_pool_size)
    sessionmaker = create_sessionmaker(engine)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        # The daily jobs run in this process, in its one Uvicorn worker (AD-21).
        jobs = None
        if settings.jobs_enabled:
            jobs = asyncio.create_task(job_loop(engine, sessionmaker, kernel, settings))
        try:
            yield
        finally:
            if jobs is not None:
                jobs.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await jobs
            await engine.dispose()

    app = FastAPI(
        title=API_TITLE,
        version=API_VERSION,
        lifespan=lifespan,
        # Served by install_schema_routes, in the committed form (AD-13).
        openapi_url=None,
        docs_url=None,
        redoc_url=None,
    )
    app.state.settings = settings
    app.state.kernel = kernel
    app.state.content = content
    app.state.engine = engine
    app.state.sessionmaker = sessionmaker
    # The one email sender, picked from the settings at startup (AD-11).
    app.state.email_sender = pick_sender(settings)

    install_error_handlers(app)
    app.add_middleware(AccessMiddleware)
    install_schema_routes(app, settings.docs_enabled)
    add_component_schemas(app, game_request_schemas(kernel))
    app.include_router(build_health_router())
    app.include_router(build_account_router(kernel))
    app.include_router(build_session_router())
    app.include_router(build_reset_router())
    app.include_router(build_game_router(kernel))
    # The read-only loan quote, `GET /api/game/quote` (Story 7.3, AD-13).
    app.include_router(build_credit_router(kernel))
    app.include_router(build_disclosure_router())
    return app


def make_app() -> FastAPI:
    """The factory Uvicorn runs (`uvicorn --factory app.main:make_app`)."""
    return create_app(build_kernel())
