"""The FR-1 validators, without a database."""

import pytest

from app.features.account.validation import (
    Limits,
    is_valid_email,
    nickname_error,
    normalize_email,
    normalize_nickname,
    password_error,
    validate_sign_up,
)
from app.shared.api.errors import AppError, ErrorCode, FieldCode, FieldError

LIMITS = Limits(password_min=8, password_max=128, nickname_min=2, nickname_max=16)


@pytest.mark.parametrize(
    ("raw", "normalized"),
    [
        (" Markus@Eksempel.no", "markus@eksempel.no"),
        ("markus@eksempel.no", "markus@eksempel.no"),
        ("\tOla.Nord+Spill@EKS.no \n", "ola.nord+spill@eks.no"),
    ],
)
def test_normalize_email_trims_and_lowercases_only(raw: str, normalized: str) -> None:
    assert normalize_email(raw) == normalized


@pytest.mark.parametrize(
    "email",
    [
        "a@b.no",
        "ola.nord+tag@eks.no",
        "ola@sub.eks.no",
        "æøå@eksempel.no",
        "x@" + "d" * 249 + ".no",
    ],
)
def test_valid_email(email: str) -> None:
    assert is_valid_email(email)


@pytest.mark.parametrize(
    "email",
    [
        "",
        "ola",
        "ola@",
        "@eks.no",
        "ola@eks",
        "ola@.no",
        "ola@eks.",
        "ola@@eks.no",
        "a@b@eks.no",
        "o la@eks.no",
        "ola@eks\u00a0.no",
        "x@" + "d" * 250 + ".no",  # 255 characters
        "ola\u0000@eks.no",
        "ola\x07@eks.no",
        "ola\ud800@eks.no",
    ],
)
def test_invalid_email(email: str) -> None:
    assert not is_valid_email(email)


def test_normalize_nickname_is_nfc_then_trim() -> None:
    assert normalize_nickname("  Bjo\u0308rn ") == "Björn"
    assert normalize_nickname("a\u030ase") == "åse"


@pytest.mark.parametrize("nickname", ["Mak", "Åse", "Ola-Nord", "Ola Nord", "Ab12", "Zoë", "Ля"])
def test_nickname_accepted(nickname: str) -> None:
    assert nickname_error(nickname, LIMITS) is None


@pytest.mark.parametrize(
    ("nickname", "code"),
    [
        ("", FieldCode.too_short),
        ("a", FieldCode.too_short),
        ("a" * 17, FieldCode.too_long),
        ("Ola!", FieldCode.invalid_chars),
        ("Ola_N", FieldCode.invalid_chars),
        ("Ola\u00a0N", FieldCode.invalid_chars),
        ("\u0661\u0662\u0663", FieldCode.invalid_chars),  # digits other than 0-9
        ("a\u0301\u0301", FieldCode.invalid_chars),  # a mark with no composed form
    ],
)
def test_nickname_refused(nickname: str, code: FieldCode) -> None:
    assert nickname_error(nickname, LIMITS) == code


@pytest.mark.parametrize(
    ("password", "code"),
    [
        ("x" * 7, FieldCode.too_short),
        ("x" * 8, None),
        (" " * 8, None),
        ("x" * 128, None),
        ("x" * 129, FieldCode.too_long),
        ("å" * 128, None),  # code points, not bytes
    ],
)
def test_password_counts_code_points_only(password: str, code: FieldCode | None) -> None:
    assert password_error(password, LIMITS) == code


def test_validate_sign_up_normalizes() -> None:
    sign_up = validate_sign_up(" Ola@Eks.no ", " passord ", " Bjo\u0308rn ", LIMITS)
    assert sign_up.email == "ola@eks.no"
    assert sign_up.password == " passord "
    assert sign_up.nickname == "Björn"


def test_the_daily_checks_sign_up_passes_validation() -> None:
    """#92: the daily check's body (a fresh address on `example.invalid`, 32 hex characters,
    «Sjekk») must reach the sign-up guard, not stop at `422 invalid_input`."""
    sign_up = validate_sign_up(
        "daily-check-0123456789abcdef@example.invalid", "0" * 32, "Sjekk", LIMITS
    )
    assert sign_up.email == "daily-check-0123456789abcdef@example.invalid"


def test_validate_sign_up_collects_every_failing_field() -> None:
    with pytest.raises(AppError) as caught:
        validate_sign_up("ola@", "kort", "a", LIMITS)
    assert caught.value.code == ErrorCode.invalid_input
    assert caught.value.status == 422
    assert caught.value.fields == [
        FieldError(field="email", code=FieldCode.invalid_email),
        FieldError(field="password", code=FieldCode.too_short),
        FieldError(field="nickname", code=FieldCode.too_short),
    ]


def test_limits_come_from_the_caller() -> None:
    strict = Limits(password_min=12, password_max=20, nickname_min=3, nickname_max=4)
    assert password_error("x" * 11, strict) == FieldCode.too_short
    assert nickname_error("abcde", strict) == FieldCode.too_long
