"""`GET /api/game` (AD-13, AD-18).

In Epic 1 it answers only `401 not_logged_in`, or `200` with `status: none` (no
playthrough yet) and the player's `nickname`, the field AD-13's player view also
carries (changed in Story 1.6: the menu's «Kallenavn» row reads it, and AD-18
refetches the game after a nickname change). Story 2.2 replaces the body with the
player view.
"""

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import select

from app.shared.api.auth import CurrentSession, not_logged_in
from app.shared.api.errors import ErrorEnvelope
from app.shared.persistence.db import DbSession
from app.shared.persistence.models import User


class GameView(BaseModel):
    status: Literal["none"]
    # Shown only to the player, never logged (NFR-3).
    nickname: str


def build_life_router() -> APIRouter:
    router = APIRouter(prefix="/api", tags=["game"])

    @router.get(
        "/game",
        responses={
            401: {"model": ErrorEnvelope, "description": "`not_logged_in`: no valid session."},
            500: {"model": ErrorEnvelope, "description": "`internal_error`."},
        },
    )
    async def get_game(session: CurrentSession, db: DbSession) -> GameView:
        """The caller's game. Also the frontend's check that a session is valid."""
        nickname = await db.scalar(select(User.nickname).where(User.id == session.user_id))
        if nickname is None:
            # The user was deleted after the session check.
            raise not_logged_in()
        return GameView(status="none", nickname=nickname)

    return router
