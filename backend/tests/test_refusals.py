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


def test_the_bsu_refusals_have_their_tags_and_texts() -> None:
    """Story 3.2: a used-up cap is an amount refusal at the field (422); a closed BSU and
    no BSU are turn refusals (409) shown as a chrome line."""
    assert (REFUSALS["bsu_cap_used"], REFUSALS["bsu_closed"], REFUSALS["no_bsu"]) == (
        "input",
        "turn",
        "turn",
    )
    assert REFUSAL_STATUS["turn"] == 409
    assert MESSAGES[ErrorCode.bsu_cap_used] == "Årets BSU-tak er brukt opp."
    assert MESSAGES[ErrorCode.bsu_closed] == "BSU-en er avsluttet."
    assert MESSAGES[ErrorCode.no_bsu] == "Du har ingen BSU å ta ut."


def test_the_cost_stop_refusals_are_turn_refusals_with_their_texts() -> None:
    """Story 3.3: a cost that isn't running and a cost still bound are turn refusals (409)
    shown as a chrome line."""
    assert (REFUSALS["cost_not_running"], REFUSALS["cost_bound"]) == ("turn", "turn")
    assert MESSAGES[ErrorCode.cost_not_running] == "Denne utgiften er stoppet eller finnes ikke."
    assert MESSAGES[ErrorCode.cost_bound] == (
        "Bindingstiden er ikke over ennå, så du kan ikke stoppe utgiften."
    )


def test_the_job_refusals_are_turn_refusals_with_their_texts() -> None:
    """Story 6.3: a job already held and no job to quit are turn refusals (409) shown as a
    chrome line."""
    assert (REFUSALS["job_held"], REFUSALS["no_job"]) == ("turn", "turn")
    assert MESSAGES[ErrorCode.job_held] == "Du har allerede en jobb. Si opp den før du tar en ny."
    assert MESSAGES[ErrorCode.no_job] == "Du har ingen jobb å si opp."
