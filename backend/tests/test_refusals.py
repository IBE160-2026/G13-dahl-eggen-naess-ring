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
