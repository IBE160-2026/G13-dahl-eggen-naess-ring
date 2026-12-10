"""Rule 13's measures (AD-9, spine «Shared kernel: engine»): the goals. Pure.

Story 5.2 needs goal 1's progress for the bank's threshold messages, so this module starts
minimal: `net_savings(state)`, the current account plus savings, read from the ledger's
balances only, never from the month totals. BSU (Story 3.2) and debt (Epic 7) join it when
they are built, and Story 3.6 builds the rest (`progress`, `available_money`, `debt`,
`check`, `record_month_end`). Any engine code may call it; `ledger.py` never does.
"""

from pydantic import BaseModel

from app.shared.engine.ledger import LedgerSection
from app.shared.engine.state import section


def net_savings(state: BaseModel) -> int:
    """The player's savings toward goal 1, in kroner: the current account plus savings."""
    ledger = section(state, LedgerSection)
    return ledger.current.amount + ledger.savings.amount
