"""`GET /api/health` (Health convention). No auth.

200 once the database answers `SELECT 1`; `503 unavailable` within about two
seconds when it doesn't. Content needs no check here: it is loaded and checked
before the app exists, so an app that answers has its content (AD-7).
"""

import asyncio
import logging
from typing import Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel
from sqlalchemy import text

from app.shared.api.errors import AppError, ErrorCode, ErrorEnvelope

logger = logging.getLogger("app.health")

DB_TIMEOUT_S = 2.0


class HealthOk(BaseModel):
    status: Literal["ok"]


def build_health_router() -> APIRouter:
    router = APIRouter(prefix="/api", tags=["health"])

    @router.get(
        "/health",
        responses={503: {"model": ErrorEnvelope, "description": "The database does not answer."}},
    )
    async def health(request: Request) -> HealthOk:
        try:
            async with asyncio.timeout(DB_TIMEOUT_S):
                async with request.app.state.engine.connect() as connection:
                    await connection.execute(text("SELECT 1"))
        except Exception as exc:  # any failure to reach the database is "unavailable"
            logger.warning(
                "database unreachable",
                extra={"code": ErrorCode.unavailable.value, "error": type(exc).__name__},
            )
            raise AppError(ErrorCode.unavailable, 503) from None
        return HealthOk(status="ok")

    return router
