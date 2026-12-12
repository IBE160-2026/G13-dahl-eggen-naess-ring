"""`AppError`, the stable codes and the error envelope (AD-13).

Every error leaves the API as the envelope `{code, message, state, fields?, reset_by?}`.
`message` is plain Norwegian (NFR-8). `state` carries the current player view when
the pipeline refuses a game request (`409`, among them `already_chosen`, `wrong_step`,
`cannot_continue`, `plan_changed` and `game_ended`, `422 request_id_reused`,
`422 invalid_option`, the money actions' `422 amount_not_whole`, `amount_not_positive`,
`amount_out_of_range` and `bsu_cap_used`, the BSU's `409 bsu_closed` and `no_bsu`, and the
everyday cost stop's `409 cost_not_running` and `cost_bound`, the job's `409 job_held`
and `no_job`, the hours and extra shifts' `409 request_pending`, `offer_not_open` and
`no_extra_shifts`, the card's `409 card_held`, `no_steady_wage` and `no_card` and
`422 amount_not_in_steps`, the family loan's `409 no_family_loan`, the consumer loan's
`409 loan_held`, `loan_cap_too_low` and `no_loan`, and the payment plan's `409 card_blocked`
and `no_payment_plan`) and is null otherwise;
the game routes declare it with their own `GameErrorEnvelope`.
`fields` comes with request-validation refusals (`422 invalid_input`) and with
account-form refusals of any status. `reset_by` comes only with
`410 reset_link_invalid` (AD-11). Unhandled exceptions become
`500 internal_error` in the access middleware, not here.
"""

import logging
from enum import StrEnum
from typing import Any, Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger("app.errors")


class ErrorCode(StrEnum):
    not_found = "not_found"
    method_not_allowed = "method_not_allowed"
    invalid_input = "invalid_input"
    internal_error = "internal_error"
    unavailable = "unavailable"
    not_logged_in = "not_logged_in"
    login_failed = "login_failed"
    email_in_use = "email_in_use"
    rate_limited = "rate_limited"
    game_changed = "game_changed"
    wrong_month = "wrong_month"
    request_id_reused = "request_id_reused"
    already_chosen = "already_chosen"
    wrong_step = "wrong_step"
    invalid_option = "invalid_option"
    cannot_continue = "cannot_continue"
    plan_changed = "plan_changed"
    game_ended = "game_ended"
    amount_not_whole = "amount_not_whole"
    amount_not_positive = "amount_not_positive"
    amount_out_of_range = "amount_out_of_range"
    bsu_cap_used = "bsu_cap_used"
    bsu_closed = "bsu_closed"
    no_bsu = "no_bsu"
    cost_not_running = "cost_not_running"
    cost_bound = "cost_bound"
    job_held = "job_held"
    no_job = "no_job"
    request_pending = "request_pending"
    offer_not_open = "offer_not_open"
    no_extra_shifts = "no_extra_shifts"
    card_held = "card_held"
    no_steady_wage = "no_steady_wage"
    no_card = "no_card"
    amount_not_in_steps = "amount_not_in_steps"
    no_family_loan = "no_family_loan"
    loan_held = "loan_held"
    loan_cap_too_low = "loan_cap_too_low"
    no_loan = "no_loan"
    card_blocked = "card_blocked"
    no_payment_plan = "no_payment_plan"
    reset_link_invalid = "reset_link_invalid"
    wrong_password = "wrong_password"
    sign_up_closed = "sign_up_closed"
    # Only Caddy answers it, in the playtest, to a request without the origin secret
    # (AD-12, infra/modes/playtest.caddy); listed so the contract names every code.
    origin_refused = "origin_refused"


class FieldCode(StrEnum):
    missing = "missing"
    wrong_type = "wrong_type"
    too_short = "too_short"
    too_long = "too_long"
    invalid_chars = "invalid_chars"
    invalid_email = "invalid_email"
    email_in_use = "email_in_use"
    wrong_password = "wrong_password"
    # Only a code: the field text is the frontend's (messages.ts), worded as
    # MESSAGES[ErrorCode.sign_up_closed].
    sign_up_closed = "sign_up_closed"


MESSAGES: dict[ErrorCode, str] = {
    ErrorCode.not_found: "Fant ikke det du lette etter.",
    ErrorCode.method_not_allowed: "Det går ikke an å gjøre dette her.",
    ErrorCode.invalid_input: "Noe i forespørselen mangler eller er feil.",
    ErrorCode.internal_error: "Noe gikk galt hos oss. Prøv igjen om litt.",
    ErrorCode.unavailable: "LifeMode er ikke tilgjengelig akkurat nå. Prøv igjen om litt.",
    ErrorCode.not_logged_in: "Du er ikke logget inn.",
    ErrorCode.login_failed: "Feil e-post eller passord.",
    ErrorCode.email_in_use: (
        "Det finnes allerede en bruker med denne e-posten. Logg inn eller lag nytt passord."
    ),
    ErrorCode.rate_limited: "For mange forsøk herfra. Prøv igjen om en stund.",
    ErrorCode.game_changed: "Spillet er endret siden du så det. Se over og prøv igjen.",
    ErrorCode.wrong_month: "Dette gjelder en annen måned enn den spillet er i.",
    ErrorCode.request_id_reused: "Denne forespørselen er allerede brukt til noe annet.",
    ErrorCode.already_chosen: "Du har allerede valgt her.",
    ErrorCode.wrong_step: "Det steget er ikke åpent ennå.",
    ErrorCode.invalid_option: "Det valget finnes ikke her. Velg et av alternativene du ser.",
    ErrorCode.cannot_continue: "Gjør ferdig valget ditt før du fortsetter.",
    ErrorCode.plan_changed: "Planen for måneden er endret siden du så den. Se over og prøv igjen.",
    ErrorCode.game_ended: "Dette livet er ferdig.",
    # Story 3.1 (EXPERIENCE «Amount refused»): the field shows these; out of range shows the
    # refused view's own range («Velg et beløp fra 1 kr til 300 kr.»).
    ErrorCode.amount_not_whole: "Skriv beløpet i hele kroner, uten øre.",
    ErrorCode.amount_not_positive: "Skriv et beløp over 0 kr.",
    ErrorCode.amount_out_of_range: "Velg et beløp du har på kontoen du flytter fra.",
    # Story 3.2 (rule 9): the cap refusal shows at the field; the other two as a chrome line.
    ErrorCode.bsu_cap_used: "Årets BSU-tak er brukt opp.",
    ErrorCode.bsu_closed: "BSU-en er avsluttet.",
    ErrorCode.no_bsu: "Du har ingen BSU å ta ut.",
    # Story 3.3 (rule 14): stopping an everyday cost, shown as a chrome line.
    ErrorCode.cost_not_running: "Denne utgiften er stoppet eller finnes ikke.",
    ErrorCode.cost_bound: "Bindingstiden er ikke over ennå, så du kan ikke stoppe utgiften.",
    # Story 6.3 (FR-47): taking or quitting a job, shown as a chrome line.
    ErrorCode.job_held: "Du har allerede en jobb. Si opp den før du tar en ny.",
    ErrorCode.no_job: "Du har ingen jobb å si opp.",
    # Story 6.6 (FR-47): hours requests, employer offers and extra shifts, as a chrome line.
    ErrorCode.request_pending: (
        "Du har allerede spurt om timer. Vent på svaret, eller svar på tilbudet."
    ),
    ErrorCode.offer_not_open: "Tilbudet er ikke åpent nå.",
    ErrorCode.no_extra_shifts: "Du har ingen ekstravakter som kan avsluttes.",
    # Story 7.1 (rule 5, FR-26): the card. The steps refusal shows at the amount field.
    ErrorCode.card_held: "Du har allerede fått et kredittkort.",
    ErrorCode.no_steady_wage: (
        "Du trenger fast lønn de siste tre månedene for å få kredittkort eller forbrukslån."
    ),
    ErrorCode.no_card: "Du har ikke kredittkort.",
    ErrorCode.amount_not_in_steps: "Velg et beløp i hele hundrelapper.",
    ErrorCode.no_family_loan: "Du har ikke noe lån fra familien.",
    # Story 7.3 (rule 4, FR-25): the consumer loan, shown as a chrome line.
    ErrorCode.loan_held: "Du har allerede et forbrukslån. Betal det ned før du tar et nytt.",
    ErrorCode.loan_cap_too_low: "Banken låner deg ikke penger nå.",
    ErrorCode.no_loan: "Du har ikke noe forbrukslån.",
    # Story 7.8 (rule 15): the payment plan, shown as a chrome line.
    ErrorCode.card_blocked: "Kortet er sperret til nedbetalingsplanen er betalt.",
    ErrorCode.no_payment_plan: "Du har ingen nedbetalingsplan.",
    ErrorCode.reset_link_invalid: "Lenken virker ikke lenger.",
    ErrorCode.wrong_password: "Feil passord.",
    # EXPERIENCE State Patterns, «Sign-up closed» (FR-50): neutral, says nothing of a user.
    ErrorCode.sign_up_closed: (
        "Påmeldingen er bare for inviterte testere. Bruk e-postadressen invitasjonen ble sendt "
        "til, eller ta kontakt med teamet."
    ),
    # Caddy's 403 body says the same (tests/test_api_errors.py).
    ErrorCode.origin_refused: "Denne adressen tar bare imot forespørsler fra LifeMode.",
}

# Who gives the player a reset link (AD-11): an email, or the team (the playtest).
ResetBy = Literal["email", "team"]


class FieldError(BaseModel):
    field: str
    code: FieldCode


class ErrorEnvelope(BaseModel):
    code: ErrorCode
    message: str
    state: None = None
    fields: list[FieldError] | None = None
    # Only on `410 reset_link_invalid` (AD-11).
    reset_by: ResetBy | None = None


class AppError(Exception):
    """The one way to raise an error the client sees.

    `state` is the current player view, already dumped as JSON data; only the game
    pipeline's refusals set it.
    """

    def __init__(
        self,
        code: ErrorCode,
        status: int,
        fields: list[FieldError] | None = None,
        *,
        state: dict[str, Any] | None = None,
        reset_by: ResetBy | None = None,
    ) -> None:
        super().__init__(code.value)
        self.code = code
        self.status = status
        self.fields = fields
        self.state = state
        self.reset_by = reset_by


def envelope(
    code: ErrorCode,
    fields: list[FieldError] | None = None,
    *,
    state: dict[str, Any] | None = None,
    reset_by: ResetBy | None = None,
) -> dict[str, Any]:
    body: dict[str, Any] = {"code": code.value, "message": MESSAGES[code], "state": state}
    if fields is not None:
        body["fields"] = [f.model_dump(mode="json") for f in fields]
    if reset_by is not None:
        body["reset_by"] = reset_by
    return body


def error_response(
    code: ErrorCode,
    status: int,
    fields: list[FieldError] | None = None,
    headers: dict[str, str] | None = None,
    *,
    state: dict[str, Any] | None = None,
    reset_by: ResetBy | None = None,
) -> JSONResponse:
    return JSONResponse(
        envelope(code, fields, state=state, reset_by=reset_by), status_code=status, headers=headers
    )


def keep_cookie_on_refusal(request: Request, set_cookie: str) -> None:
    """Remembers a refreshed session cookie (`Set-Cookie` value) for this request.

    The session check slides the session and sets the cookie on FastAPI's response, but an
    `AppError` refusal is answered with a fresh response that would drop it, although
    `get_db` commits the slide on a refusal (#184). `auth.py` imports this module, so the
    header value goes through `request.state` instead.
    """
    request.state.refreshed_session_cookie = set_cookie


async def _app_error(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, AppError)
    response = error_response(
        exc.code, exc.status, exc.fields, state=exc.state, reset_by=exc.reset_by
    )
    cookie = getattr(request.state, "refreshed_session_cookie", None)
    if cookie is not None and exc.code != ErrorCode.not_logged_in:
        # The slide was committed with the refusal; its new `exp` must reach the client.
        response.headers.append("set-cookie", cookie)
    return response


_HTTP_CODES = {404: ErrorCode.not_found, 405: ErrorCode.method_not_allowed}


async def _http_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, StarletteHTTPException)
    code = _HTTP_CODES.get(exc.status_code)
    if code is None:
        # Our code raises AppError; any other Starlette status is unexpected.
        logger.error("unmapped http status", extra={"status": exc.status_code})
        return error_response(ErrorCode.internal_error, 500)
    return error_response(code, exc.status_code, headers=exc.headers)


def _field_errors(exc: RequestValidationError) -> list[FieldError]:
    fields: list[FieldError] = []
    for error in exc.errors():
        loc = [str(part) for part in error.get("loc", ())]
        if error.get("type") == "json_invalid":
            name = "body"
        else:
            # Drop the source ("body", "query", "path", ...) and keep the field path.
            name = ".".join(loc[1:]) or (loc[0] if loc else "body")
        # A union member's left-out tag is a missing field, not a wrong type.
        missing = error.get("type") in ("missing", "union_tag_not_found")
        code = FieldCode.missing if missing else FieldCode.wrong_type
        item = FieldError(field=name, code=code)
        if item not in fields:
            fields.append(item)
    return fields


async def _validation_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)
    return error_response(ErrorCode.invalid_input, 422, _field_errors(exc))


def install_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppError, _app_error)
    app.add_exception_handler(StarletteHTTPException, _http_error)
    app.add_exception_handler(RequestValidationError, _validation_error)
