"""`AppError`, the stable codes and the error envelope (AD-13).

Every error leaves the API as the envelope `{code, message, state, fields?}`.
`message` is plain Norwegian (NFR-8). `state` carries the current player view when
the pipeline refuses a game request and is null otherwise (always null so far).
`fields` comes with request-validation refusals (`422 invalid_input`) and with
account-form refusals of any status. Unhandled exceptions become
`500 internal_error` in the access middleware, not here.
"""

import logging
from enum import StrEnum
from typing import Any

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
    sign_up_closed = "sign_up_closed"


class FieldCode(StrEnum):
    missing = "missing"
    wrong_type = "wrong_type"
    too_short = "too_short"
    too_long = "too_long"
    invalid_chars = "invalid_chars"
    invalid_email = "invalid_email"
    email_in_use = "email_in_use"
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
    # EXPERIENCE State Patterns, «Sign-up closed» (FR-50): neutral, says nothing of a user.
    ErrorCode.sign_up_closed: (
        "Påmeldingen er bare for inviterte testere. Bruk e-postadressen invitasjonen ble sendt "
        "til, eller ta kontakt med teamet."
    ),
}


class FieldError(BaseModel):
    field: str
    code: FieldCode


class ErrorEnvelope(BaseModel):
    code: ErrorCode
    message: str
    state: None = None
    fields: list[FieldError] | None = None


class AppError(Exception):
    """The one way to raise an error the client sees."""

    def __init__(
        self, code: ErrorCode, status: int, fields: list[FieldError] | None = None
    ) -> None:
        super().__init__(code.value)
        self.code = code
        self.status = status
        self.fields = fields


def envelope(code: ErrorCode, fields: list[FieldError] | None = None) -> dict[str, Any]:
    body: dict[str, Any] = {"code": code.value, "message": MESSAGES[code], "state": None}
    if fields is not None:
        body["fields"] = [f.model_dump(mode="json") for f in fields]
    return body


def error_response(
    code: ErrorCode,
    status: int,
    fields: list[FieldError] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    return JSONResponse(envelope(code, fields), status_code=status, headers=headers)


async def _app_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, AppError)
    return error_response(exc.code, exc.status, exc.fields)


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
        code = FieldCode.missing if error.get("type") == "missing" else FieldCode.wrong_type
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
