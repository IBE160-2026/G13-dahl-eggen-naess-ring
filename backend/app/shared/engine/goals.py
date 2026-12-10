"""Rule 13's measures (AD-9, spine «Shared kernel: engine»): the goals. Pure.

Story 5.2 needs goal 1's progress for the bank's threshold messages, so this module starts
minimal: `net_savings(state)`, rule 13's current account plus savings plus BSU, read from
the ledger's balances only, never from the month totals. Debt (Epic 7) joins it when it is
built, and Story 3.6 builds the rest (`progress`, `available_money`, `debt`,
`check`, `record_month_end`). Any engine code may call it; `ledger.py` never does.
"""

from pydantic import BaseModel

from app.shared.engine.ledger import LedgerSection
from app.shared.engine.state import section


def net_savings(state: BaseModel) -> int:
    """The player's savings toward goal 1, in kroner (rule 13): the current account plus
    savings plus the BSU (Story 3.2)."""
    ledger = section(state, LedgerSection)
    return ledger.current.amount + ledger.savings.amount + ledger.bsu.amount
