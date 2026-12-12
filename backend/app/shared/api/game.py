"""`GET /api/game` and `POST /api/game/actions` (AD-2, AD-4, AD-13, AD-18).

Every game response is the envelope `{result?, state, server_time, recap_threshold,
client_times}`, where `state` is the player view. The action route reads the raw body
and validates it with `kernel.game_request_type` in strict JSON mode: unknown fields
are ignored, and a missing field, a `null` or another type is `422 invalid_input`
with `state: null`, its field paths without the union tag (`action.life_goal`). The
pipeline's refusals (`409`, among them `wrong_step` while an earlier setup step is
open, `422 request_id_reused`, `422 invalid_option`, the `422 amount_*` codes) carry
the current view in `state`, so both routes declare `GameErrorEnvelope`. No `GET` writes game state.
The action route puts the validated action's `type` and, once the pipeline answers, whether
it was a replay on the request state; the access middleware copies both into its line (#485).
"""

from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Request
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, TypeAdapter, ValidationError, create_model
from pydantic.json_schema import models_json_schema

from app.settings import Settings
from app.shared.api.auth import CurrentSession
from app.shared.api.deps import AppSettings
from app.shared.api.errors import ErrorCode, FieldError
from app.shared.engine.content_model import ContentSet
from app.shared.engine.kernel import Kernel
from app.shared.persistence.db import DbSession
from app.shared.persistence.game import GameAnswer, load_envelope, run_game_request

REF_TEMPLATE = "#/components/schemas/{model}"
REQUEST_BODY = {
    "required": True,
    "content": {"application/json": {"schema": {"$ref": REF_TEMPLATE.format(model="GameRequest")}}},
}


class GameResult(BaseModel):
    """A reference to an entry in the state's results, never rendered text (AD-13)."""

    result_id: str | None
    replayed: bool


class ClientTimes(BaseModel):
    """Seconds: when «Prøver fortsatt …» shows (FR-6), and the idle refetch (FR-8)."""

    saving_notice_s: int
    idle_refetch_s: int


def game_request_schemas(kernel: Kernel) -> dict[str, Any]:
    """The request body's schemas (`GameRequest` and its members), for `components`."""
    _, schema = models_json_schema(
        [(kernel.game_request_type, "validation")], ref_template=REF_TEMPLATE
    )
    defs: dict[str, Any] = schema["$defs"]
    return defs


def _validation_errors(exc: ValidationError, tags: frozenset[str]) -> list[dict[str, Any]]:
    """Pydantic's errors with `loc` under `body` and the union tag dropped."""
    errors = []
    for error in exc.errors(include_url=False, include_context=False, include_input=False):
        loc = list(error["loc"])
        if len(loc) >= 2 and loc[0] == "action" and loc[1] in tags:
            del loc[1]
        errors.append({**error, "loc": ("body", *loc)})
    return errors


def build_game_router(kernel: Kernel) -> APIRouter:
    view_type = kernel.player_view_type
    envelope_type = create_model(
        "GameEnvelope",
        __doc__="Every game response (AD-13). `state` is the player view.",
        result=(GameResult | None, None),
        state=(view_type, ...),
        server_time=(datetime, ...),
        recap_threshold=(int, ...),
        client_times=(ClientTimes, ...),
    )
    error_type = create_model(
        "GameErrorEnvelope",
        __doc__="A game refusal; `state` is the current view on `409`, "
        "`422 request_id_reused`, `422 invalid_option` and the `422 amount_*` codes, else null.",
        code=(ErrorCode, ...),
        message=(str, ...),
        state=(view_type | None, None),
        fields=(list[FieldError] | None, None),
    )
    request_adapter: TypeAdapter[Any] = TypeAdapter(kernel.game_request_type)
    tags = kernel.action_tags
    responses: dict[int | str, dict[str, Any]] = {
        401: {"model": error_type, "description": "`not_logged_in`: no valid session."},
        409: {
            "model": error_type,
            "description": "`game_changed`, `wrong_month`, `already_chosen`, `plan_changed`: "
            "the turn or the game has moved on (a start on an active life, or one that doesn't "
            "name the finished life it replaces, is `game_changed`); `wrong_step`: an earlier "
            "setup step comes first, or the life is ended early during setup; "
            "`cannot_continue`: the month's choice isn't made; `game_ended`: the life is over "
            "(ending it early again included); `bsu_closed`: the BSU is closed; `no_bsu`: "
            "there is no BSU to withdraw; `cost_not_running`: no running everyday cost has "
            "that id; `cost_bound`: the cost's binding period isn't over; `job_held`: a job "
            "is already held; `no_job`: there is no job to quit or ask for hours in; "
            "`request_pending`: an hours request or offer is already open; "
            "`offer_not_open`: the employer's offer isn't open; `no_extra_shifts`: no extra "
            "shifts to end; `card_held`: a card was already taken; `no_steady_wage`: no wage "
            "in each of the last three months; `no_card`: there is no card; "
            "`no_family_loan`: there is no family loan; `loan_held`: a consumer loan is "
            "running; `loan_cap_too_low`: the most the player can borrow is below the "
            "smallest loan; `no_loan`: there is no consumer loan; `card_blocked`: the card "
            "is blocked while a payment plan runs; `no_payment_plan`: there is no payment "
            "plan.",
        },
        422: {
            "model": error_type,
            "description": "`invalid_input` (state null), `request_id_reused`, `invalid_option`, "
            "or a money action's amount: `amount_not_whole`, `amount_not_positive`, "
            "`amount_out_of_range`, `bsu_cap_used`, `amount_not_in_steps`.",
        },
        500: {
            "model": error_type,
            "description": "`internal_error`, also when no play library is loaded.",
        },
    }

    def envelope(answer: GameAnswer, settings: Settings, now: datetime) -> BaseModel:
        return envelope_type(
            result=answer.result,
            state=answer.view,
            server_time=now,
            recap_threshold=settings.recap_threshold_s,
            client_times=ClientTimes(
                saving_notice_s=settings.saving_notice_s,
                idle_refetch_s=settings.idle_refetch_s,
            ),
        )

    router = APIRouter(prefix="/api", tags=["game"])

    @router.get("/game", response_model=envelope_type, responses=responses)
    async def get_game(
        request: Request, session: CurrentSession, db: DbSession, settings: AppSettings
    ) -> Any:
        """The caller's game. Also the frontend's check that a session is valid."""
        content: ContentSet = request.app.state.content
        answer = await load_envelope(db, session.user_id, content, kernel, settings)
        return envelope(answer, settings, datetime.now(UTC))

    @router.post(
        "/game/actions",
        response_model=envelope_type,
        responses=responses,
        openapi_extra={"requestBody": REQUEST_BODY},
    )
    async def post_action(
        request: Request, session: CurrentSession, db: DbSession, settings: AppSettings
    ) -> Any:
        """Every state-changing game request (AD-4): `{request_id, playthrough_id, month,
        action}`. A repeated `request_id` answers the current view, `replayed: true`."""
        raw = await request.body()
        try:
            body = request_adapter.validate_json(raw, strict=True)
        except ValidationError as exc:
            raise RequestValidationError(_validation_errors(exc, tags)) from None
        # The access line names the action (#485): only the validated type literal.
        request.state.action = body.action.type
        now = datetime.now(UTC)
        content: ContentSet = request.app.state.content
        answer = await run_game_request(
            db,
            user_id=session.user_id,
            session_id=session.id,
            body=body,
            content=content,
            kernel=kernel,
            settings=settings,
            now=now,
        )
        if answer.result is not None:
            request.state.replayed = answer.result["replayed"]
        return envelope(answer, settings, now)

    return router
