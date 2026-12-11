"""`GET /api/game/quote` (FR-25, AD-13, AD-18, Story 7.3): what a consumer loan costs.

`?kind=loan&amount=&term=` answers `{quote, server_time}`: the engine's `loan.quote` for
`amount` kroner over `term` months, the same figures and formatting the view's quotes have.
It is a plain read: it writes nothing, it is no game action (no `request_id`, no
`action_log`, no `state`), and the frontend keeps the answer in the sheet, never in the
store. It needs a session (`401 not_logged_in`). Then, in this order:

- `404 not_found` with no playthrough;
- `409 game_ended` when the life isn't active;
- the refusal `take_loan` would get, from the same eligibility function `loan.loan_cap`
  with its code and status (`409 wrong_step`, `422 invalid_option`, `409 loan_held`,
  `no_steady_wage` or `loan_cap_too_low`), so the two never disagree (#123);
- `422 invalid_input` for a term not in the config's list, or an amount outside the
  smallest loan to the cap or not in whole steps.

A missing parameter, one that isn't an integer, or a `kind` other than `loan` is
`422 invalid_input` with its field, from request validation.
"""

import logging
from datetime import UTC, datetime
from typing import Any, Literal

from fastapi import APIRouter, Query, Request
from pydantic import BaseModel
from sqlalchemy import select

from app.features.credit.engine.loan import LoanQuote, amount_ok, loan_cap, quote, term_ok
from app.shared.api.auth import CurrentSession
from app.shared.api.errors import AppError, ErrorCode, ErrorEnvelope
from app.shared.engine.content_model import ContentIdMissing, ContentSet
from app.shared.engine.facts import merged_facts
from app.shared.engine.kernel import Kernel
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.state import GameCore, load_state, section
from app.shared.persistence.db import DbSession
from app.shared.persistence.game import PLAYTHROUGHS, REFUSAL_STATUS

logger = logging.getLogger("app.credit")


class QuoteAnswer(BaseModel):
    """A loan quote (FR-25): the engine's figures, and when the server made it."""

    quote: LoanQuote
    server_time: datetime


def _refused(code: ErrorCode, status: int, user_id: str) -> AppError:
    logger.info("quote refused", extra={"user_id": user_id, "code": code.value})
    return AppError(code, status)


def build_router(kernel: Kernel) -> APIRouter:
    router = APIRouter(prefix="/api", tags=["game"])
    responses: dict[int | str, dict[str, Any]] = {
        401: {"model": ErrorEnvelope, "description": "`not_logged_in`: no valid session."},
        404: {"model": ErrorEnvelope, "description": "`not_found`: no playthrough."},
        409: {
            "model": ErrorEnvelope,
            "description": "`game_ended`: the life is over; `wrong_step`: the setup steps "
            "are open; `loan_held`: a consumer loan is running; `no_steady_wage`: no wage in "
            "each of the last three months; `loan_cap_too_low`: the most the player can "
            "borrow is below the smallest loan.",
        },
        422: {
            "model": ErrorEnvelope,
            "description": "`invalid_option`: the loan isn't open (before 18, or months "
            "59-60); `invalid_input`: a missing or bad parameter, a term not in the list, "
            "or an amount outside the smallest loan to the cap or not in whole steps.",
        },
        500: {"model": ErrorEnvelope, "description": "`internal_error`."},
    }

    @router.get("/game/quote", responses=responses)
    async def get_quote(
        request: Request,
        session: CurrentSession,
        db: DbSession,
        kind: Literal["loan"] = Query(),
        amount: int = Query(),
        term: int = Query(),
    ) -> QuoteAnswer:
        """What a consumer loan of `amount` kroner over `term` months costs (FR-25).
        Read-only: it writes nothing."""
        content: ContentSet = request.app.state.content
        user_id = str(session.user_id)
        row = (
            await db.execute(
                select(PLAYTHROUGHS.c.state).where(PLAYTHROUGHS.c.user_id == session.user_id)
            )
        ).first()
        if row is None:
            raise _refused(ErrorCode.not_found, 404, user_id)
        state = load_state(kernel, row.state)
        core = section(state, GameCore)
        if core.status != "active":
            raise _refused(ErrorCode.game_ended, 409, user_id)
        config = content.configs.get(core.config_version)
        if config is None:
            raise ContentIdMissing("config", core.config_version, core.library_version)
        try:
            cap = loan_cap(state, config, merged_facts(state, kernel))
        except ActionRefused as refused:
            raise _refused(ErrorCode(refused.code), REFUSAL_STATUS[refused.tag], user_id) from None
        if not term_ok(config, term) or not amount_ok(config, amount, cap):
            raise _refused(ErrorCode.invalid_input, 422, user_id)
        return QuoteAnswer(quote=quote(config, amount, term), server_time=datetime.now(UTC))

    return router
