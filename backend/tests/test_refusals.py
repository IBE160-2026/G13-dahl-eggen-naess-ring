"""Every engine refusal code reaches the player as an envelope, never as a 500 (AD-13)."""

from app.shared.api.errors import MESSAGES, ErrorCode
from app.shared.engine.refusals import REFUSALS
from app.shared.persistence.game import REFUSAL_STATUS


def test_every_engine_refusal_has_an_error_code_a_message_and_a_status() -> None:
    codes = {code.value for code in ErrorCode}
    for code, tag in REFUSALS.items():
        assert code in codes, code
        assert MESSAGES[ErrorCode(code)], code
        assert tag in REFUSAL_STATUS, tag


def test_the_amount_refusals_are_input_refusals_with_the_fields_texts() -> None:
    """Story 3.1: the three amount codes are 422 refusals that carry the view, and their
    messages are the field's texts (EXPERIENCE «Amount refused»)."""
    for code in ("amount_not_whole", "amount_not_positive", "amount_out_of_range"):
        assert REFUSALS[code] == "input"
        assert REFUSAL_STATUS["input"] == 422
    assert MESSAGES[ErrorCode.amount_not_whole] == "Skriv beløpet i hele kroner, uten øre."
    assert MESSAGES[ErrorCode.amount_not_positive] == "Skriv et beløp over 0 kr."
