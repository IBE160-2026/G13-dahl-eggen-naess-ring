"""The `phone` slice's registrations into the kernel (AD-21, Stories 5.1-5.3).

Orders are unique within each point; `backend/tests/kernel_order.txt` lists them. The
messages that arrive live in the kernel's `messages` section, which the selection step
writes (AD-8), so the slice has no state section of its own. The recap's «Nye meldinger»
row takes order 30 (Story 4.3 kept it for 5.2). The offer proposer (Story 5.3) takes
message order 30, after the drawn (10) and bank (20) ones.
"""

from app.features.phone.engine.messages import (
    propose_bank_messages,
    propose_drawn_messages,
    propose_offer_messages,
)
from app.features.phone.engine.view import PhonePart, build_messages_row, build_phone
from app.shared.engine.kernel import KernelBuilder
from app.shared.engine.selection import MESSAGE
from app.shared.engine.view import RECAP_FACTS

DRAWN_MESSAGE_PROPOSER_ORDER = 10
BANK_MESSAGE_PROPOSER_ORDER = 20
OFFER_MESSAGE_PROPOSER_ORDER = 30
MESSAGES_ROW_ORDER = 30


def contribute(builder: KernelBuilder) -> None:
    builder.add_selection_proposer(MESSAGE, DRAWN_MESSAGE_PROPOSER_ORDER, propose_drawn_messages)
    builder.add_selection_proposer(MESSAGE, BANK_MESSAGE_PROPOSER_ORDER, propose_bank_messages)
    builder.add_selection_proposer(MESSAGE, OFFER_MESSAGE_PROPOSER_ORDER, propose_offer_messages)
    builder.add_view_part("phone", PhonePart, build_phone)
    builder.add_row(RECAP_FACTS, MESSAGES_ROW_ORDER, build_messages_row)
