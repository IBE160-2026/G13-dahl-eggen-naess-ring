"""The `explain` slice's registrations into the kernel (AD-21, Story 9.1).

`backend/tests/kernel_order.txt` lists them. «Hvorfor?» is one view part, `explain`,
keyed by result and bank-entry ids, so no other slice changes for it.

Story 9.5 adds the savings target (FR-57, FR-55): the section `explain` (order 80, after
`belongings`' 70) with the target pinned and the last cleared note, the action
`pin_savings_target` (now), the after-action hook that clears a target an action took (order
20, after `credit`'s crisis hook at 10), and the savings target's bank messages as a message
proposer (order 21, after `phone`'s bank messages at 20). The target and «Aktiviteter i år»
are fields of the `explain` view part; the activity spend is `work`'s fact.
"""

from app.features.explain.engine.savings_target import (
    ExplainSection,
    PinSavingsTargetAction,
    after_savings_action,
    apply_pin_savings_target,
    propose_savings_target_messages,
)
from app.features.explain.engine.view import ExplainPart, build_explain
from app.shared.engine.kernel import KernelBuilder

SECTION_ORDER = 80
SAVINGS_TARGET_HOOK_ORDER = 20
SAVINGS_TARGET_PROPOSER_ORDER = 21


def contribute(builder: KernelBuilder) -> None:
    builder.add_view_part("explain", ExplainPart, build_explain)
    builder.add_state_section("explain", ExplainSection, SECTION_ORDER)
    builder.add_action(PinSavingsTargetAction, apply_pin_savings_target, starts_next_month=False)
    builder.add_after_action(SAVINGS_TARGET_HOOK_ORDER, after_savings_action)
    builder.add_selection_proposer(
        "message", SAVINGS_TARGET_PROPOSER_ORDER, propose_savings_target_messages
    )
