"""The FR-1 validators: one nickname normalizer and one sign-up check, with the one
email normalizer from `shared.api.email`.

Stories 1.4-1.10 reuse these: login and reset match addresses through
`normalize_email`, and a nickname change checks through `nickname_error`.
"""

import unicodedata
from dataclasses import dataclass

from app.shared.api.email import is_valid_email, normalize_email
from app.shared.api.errors import AppError, ErrorCode, FieldCode, FieldError

# The email functions live in `shared.api.email` (rule of two: `playtest` uses them too)
# and are imported here, so `from ...validation import normalize_email` keeps working.

NICKNAME_PUNCTUATION = frozenset(" -")
ASCII_DIGITS = frozenset("0123456789")


@dataclass(frozen=True)
class Limits:
    """Lengths in code points, from settings (FR-1)."""

    password_min: int
    password_max: int
    nickname_min: int
    nickname_max: int


@dataclass(frozen=True)
class SignUp:
    """A sign-up that passed `validate_sign_up`, with its values normalized."""

    email: str
    password: str
    nickname: str


def normalize_nickname(raw: str) -> str:
    """NFC first, so «å» typed as a + combining ring counts as one letter, then trimmed."""
    return unicodedata.normalize("NFC", raw).strip()


def _nickname_char_ok(char: str) -> bool:
    return (
        unicodedata.category(char).startswith("L")
        or char in ASCII_DIGITS
        or char in NICKNAME_PUNCTUATION
    )


def nickname_error(nickname: str, limits: Limits) -> FieldCode | None:
    """For a normalized nickname: letters, 0-9, space and hyphen, within the lengths."""
    if len(nickname) < limits.nickname_min:
        return FieldCode.too_short
    if len(nickname) > limits.nickname_max:
        return FieldCode.too_long
    if not all(_nickname_char_ok(char) for char in nickname):
        return FieldCode.invalid_chars
    return None


def password_error(password: str, limits: Limits) -> FieldCode | None:
    """Only the length counts; the password is never trimmed or checked for content."""
    if len(password) < limits.password_min:
        return FieldCode.too_short
    if len(password) > limits.password_max:
        return FieldCode.too_long
    return None


def validate_sign_up(email: str, password: str, nickname: str, limits: Limits) -> SignUp:
    """Normalizes and checks every field, and raises one `422 invalid_input` listing
    every failing field, in the form's order."""
    sign_up = SignUp(
        email=normalize_email(email), password=password, nickname=normalize_nickname(nickname)
    )
    fields: list[FieldError] = []
    if not is_valid_email(sign_up.email):
        fields.append(FieldError(field="email", code=FieldCode.invalid_email))
    if (code := password_error(sign_up.password, limits)) is not None:
        fields.append(FieldError(field="password", code=code))
    if (code := nickname_error(sign_up.nickname, limits)) is not None:
        fields.append(FieldError(field="nickname", code=code))
    if fields:
        raise AppError(ErrorCode.invalid_input, 422, fields)
    return sign_up
