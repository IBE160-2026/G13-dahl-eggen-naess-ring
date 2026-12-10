"""Moving money between the current account and savings (FR-22, FR-45, Story 3.1). Pure.

`transfer` is a money action: it can be sent any time before continue, also while the
month's event or a result waits (event options are paid from the current account), uses
no real choice and is never a choice. Its ledger call is `transfer()` under the system
cause `transfer`, with `carry_parts=True`, so the money keeps the causes it had and
savings still trace back to the pengegave choice (FR-39, AD-9).

`amount` is `StrictInt | StrictFloat`, so a string or a bool is refused by request
validation (`422 invalid_input`). The handler refuses before it changes anything, in
this order (NFR-7): `wrong_step` while the start's setup steps are open, then
`amount_not_whole` for any float (`12.0` too, never used in arithmetic),
`amount_not_positive` for 0 or below, and `amount_out_of_range` for more than the source
holds. The pipeline refuses a life that isn't active (`game_ended`) before the handler.
"""

from typing import Literal

from pydantic import BaseModel, StrictFloat, StrictInt

from app.shared.engine import ledger
from app.shared.engine.actions import ActionModel
from app.shared.engine.context import KernelContext
from app.shared.engine.ledger import Account, LedgerSection
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.state import section

# The system cause of a transfer (AD-9: a money action is never a choice).
TRANSFER_CAUSE = ledger.system_cause("transfer")
# The accounts a transfer moves money from (FR-22). Its own type, not `Account`: when
# Story 3.2 adds `bsu` to the ledger's accounts, a transfer from the BSU is still refused
# by request validation (`422 invalid_input`), since a BSU deposit and withdrawal are
# their own actions (rule 9).
TransferSource = Literal["current", "savings"]
# Each source and the account its money goes to; a test checks every source has one.
TARGETS: dict[TransferSource, Account] = {"current": "savings", "savings": "current"}
# The smallest amount and the step of a transfer, in kroner (UX-DR44).
MIN_AMOUNT = 1
STEP = 1


class TransferAction(ActionModel):
    """Move `amount` kroner from `source` to the other account."""

    type: Literal["transfer"]
    source: TransferSource
    amount: StrictInt | StrictFloat


def transfer_max(state: BaseModel, source: TransferSource) -> int:
    """The most a transfer from `source` can move: what it holds (the view's `max`), never
    below 0 (a current account below 0, Story 3.3, has nothing to move)."""
    return max(getattr(section(state, LedgerSection), source).amount, 0)


def apply_transfer[S: BaseModel](state: S, action: TransferAction, ctx: KernelContext) -> S:
    if not ctx.facts["gift_done"]:
        raise ActionRefused("wrong_step")
    amount = action.amount
    if isinstance(amount, float):
        raise ActionRefused("amount_not_whole")
    if amount < MIN_AMOUNT:
        raise ActionRefused("amount_not_positive")
    if amount > transfer_max(state, action.source):
        raise ActionRefused("amount_out_of_range")
    return ledger.transfer(
        state,
        amount,
        source=action.source,
        target=TARGETS[action.source],
        cause=TRANSFER_CAUSE,
        flow_class="internal",
        part="transfer",
        carry_parts=True,
    )
