"""The `phone` slice's registrations into the kernel (AD-21, Stories 5.1-5.3).

Orders are unique within each point; `backend/tests/kernel_order.txt` lists them. The
messages that arrive live in the kernel's `messages` section, which the selection step
writes (AD-8), so the slice has no state section of its own. The recap's «Nye meldinger»
row takes order 30 (Story 4.3 kept it for 5.2). The offer proposer (Story 5.3) takes
message order 30, after the drawn (10) and bank (20) ones. Story 5.4 adds the
`take_option` action (its effect is now, not next month) and the `experience_bought`
fact at order 60. Story 5.5 adds the follow-up proposer (kind `follow_up`, order 10).
"""

from app.features.phone.engine.follow_ups import propose_follow_ups
from app.features.phone.engine.messages import (
    propose_bank_messages,
    propose_drawn_messages,
    propose_offer_messages,
)
from app.features.phone.engine.options import (
    TakeOptionAction,
    apply_take_option,
    provide_experience_bought,
)
from app.features.phone.engine.view import PhonePart, build_messages_row, build_phone
from app.shared.engine.kernel import KernelBuilder
from app.shared.engine.selection import FOLLOW_UP, MESSAGE
from app.shared.engine.view import RECAP_FACTS

DRAWN_MESSAGE_PROPOSER_ORDER = 10
BANK_MESSAGE_PROPOSER_ORDER = 20
OFFER_MESSAGE_PROPOSER_ORDER = 30
FOLLOW_UP_PROPOSER_ORDER = 10
MESSAGES_ROW_ORDER = 30
EXPERIENCE_BOUGHT_FACT_ORDER = 60


def contribute(builder: KernelBuilder) -> None:
    builder.add_action(TakeOptionAction, apply_take_option, starts_next_month=False)
    builder.add_fact("experience_bought", EXPERIENCE_BOUGHT_FACT_ORDER, provide_experience_bought)
    builder.add_selection_proposer(MESSAGE, DRAWN_MESSAGE_PROPOSER_ORDER, propose_drawn_messages)
    builder.add_selection_proposer(MESSAGE, BANK_MESSAGE_PROPOSER_ORDER, propose_bank_messages)
    builder.add_selection_proposer(MESSAGE, OFFER_MESSAGE_PROPOSER_ORDER, propose_offer_messages)
    builder.add_selection_proposer(FOLLOW_UP, FOLLOW_UP_PROPOSER_ORDER, propose_follow_ups)
    builder.add_view_part("phone", PhonePart, build_phone)
    builder.add_row(RECAP_FACTS, MESSAGES_ROW_ORDER, build_messages_row)
