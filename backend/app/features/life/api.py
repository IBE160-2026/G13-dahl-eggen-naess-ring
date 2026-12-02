"""`GET /api/game` (AD-13, AD-18).

In Epic 1 it answers only `401 not_logged_in`, or `200` with `status: none`
(no playthrough yet). Story 2.2 replaces the body with the player view.
"""

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from app.shared.api.auth import CurrentSession
from app.shared.api.errors import ErrorEnvelope


class GameView(BaseModel):
    status: Literal["none"]


def build_life_router() -> APIRouter:
    router = APIRouter(prefix="/api", tags=["game"])

    @router.get(
        "/game",
        responses={
            401: {"model": ErrorEnvelope, "description": "`not_logged_in`: no valid session."},
            500: {"model": ErrorEnvelope, "description": "`internal_error`."},
        },
    )
    async def get_game(session: CurrentSession) -> GameView:
        """The caller's game. Also the frontend's check that a session is valid."""
        return GameView(status="none")

    return router
