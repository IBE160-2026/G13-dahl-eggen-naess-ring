"""Engine refusals (AD-13, NFR-7). Pure.

An action handler raises `ActionRefused(code)` before it changes anything; the shell
maps the code to its `ErrorCode` and the tag to the status (turn → 409, input → 422)
and answers with the current view. The engine can't import the shell's `ErrorCode`,
so the code literals and their tags live here.
"""

from collections.abc import Mapping
from types import MappingProxyType
from typing import Literal

RefusalTag = Literal["turn", "input"]

REFUSALS: Mapping[str, RefusalTag] = MappingProxyType(
    {
        # The step was already done, or is past (409).
        "already_chosen": "turn",
        # The step isn't open yet: an earlier setup step comes first (409).
        "wrong_step": "turn",
        # An option that isn't there, or not open for this player now (422).
        "invalid_option": "input",
        # Continue while something must be done first, the first guard's reason (409).
        "cannot_continue": "turn",
        # Continue (or a plan action) sent with a stale `plan_version` (409).
        "plan_changed": "turn",
        # Any action on a life that is no longer active (409).
        "game_ended": "turn",
        # A money action's amount (Story 3.1, NFR-7), checked in this order (422): not
        # whole kroner (any JSON number with a fraction part or a decimal point, never used
        # in arithmetic), zero or below, then more than the source holds.
        "amount_not_whole": "input",
        "amount_not_positive": "input",
        "amount_out_of_range": "input",
        # A BSU deposit when this calendar year's cap is used up (Story 3.2, rule 9): an
        # amount refusal, shown at the field (422). A larger deposit is cut, not refused.
        "bsu_cap_used": "input",
        # A BSU deposit or withdrawal once the BSU is closed (409).
        "bsu_closed": "turn",
        # A BSU withdrawal with no BSU opened (409).
        "no_bsu": "turn",
        # Stopping an everyday cost (Story 3.3) that isn't running: no running cost has
        # that id, or it is already stopped (409).
        "cost_not_running": "turn",
        # Stopping an everyday cost whose binding period isn't over yet (409).
        "cost_bound": "turn",
        # Taking a job (Story 6.3) while one is held, unless the full-time job replaces a
        # part-time one (409).
        "job_held": "turn",
        # Quitting with no job held (409); Story 6.6: asking for hours with none held.
        "no_job": "turn",
        # Story 6.6 (FR-47): asking for hours while a request waits for its answer or an
        # hours offer is open (409).
        "request_pending": "turn",
        # Answering an employer offer that isn't open: none of that kind arrived this month,
        # it was answered, it lapsed, or it is a no (409).
        "offer_not_open": "turn",
        # Ending extra shifts when none run after this month, or they are already ended (409).
        "no_extra_shifts": "turn",
        # Story 7.1 (rule 5, rule 6, FR-26): a second card in the playthrough (409), a card
        # without a steady wage (409), a card action with no card (409), and a fixed card
        # payment that isn't in the config's steps (an amount refusal shown at the field,
        # 422).
        "card_held": "turn",
        "no_steady_wage": "turn",
        "no_card": "turn",
        "amount_not_in_steps": "input",
        # Story 7.4 (FR-45, FR-27): paying off a family loan with none running (409).
        "no_family_loan": "turn",
        # Story 7.3 (rule 4, FR-25, FR-45): a second consumer loan while one runs (409), a
        # cap below the smallest loan (409), and paying off a loan with none running (409).
        "loan_held": "turn",
        "loan_cap_too_low": "turn",
        "no_loan": "turn",
        # Story 7.8 (rule 15, FR-32b, FR-45): turning card use on while a payment plan runs
        # (409), and paying off a plan with none running (409).
        "card_blocked": "turn",
        "no_payment_plan": "turn",
    }
)


class ActionRefused(Exception):
    """A refusal an engine handler raises; nothing has been written.

    `reason` is the first continue guard's reason with `cannot_continue` (AD-21), for the
    refusal's log line; the player sees the code's message.
    """

    def __init__(self, code: str, reason: str | None = None) -> None:
        if code not in REFUSALS:
            raise ValueError(f"{code!r} isn't an engine refusal code")
        super().__init__(code)
        self.code = code
        self.tag: RefusalTag = REFUSALS[code]
        self.reason = reason
