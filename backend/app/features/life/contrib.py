"""The `life` slice's registrations into the kernel (AD-21).

Orders are unique within each point; `backend/tests/kernel_order.txt` lists them.
"""

from app.features.life.engine.avatar import AvatarChoiceAction, apply_avatar_choice
from app.features.life.engine.costs import (
    StopCostAction,
    apply_stop_cost,
    provide_everyday_costs,
)
from app.features.life.engine.effects import (
    FLAG_CLEAR,
    FLAG_SET,
    MONEY,
    MONTHLY_COST,
    FlagClearParams,
    FlagSetParams,
    MoneyParams,
    MonthlyCostParams,
    always_possible,
    apply_flag_clear,
    apply_flag_set,
    apply_money,
    apply_monthly_cost,
    money_possible,
)
from app.features.life.engine.event import EventChoiceAction, apply_event_choice
from app.features.life.engine.facts import (
    provide_avatar_done,
    provide_content_flags,
    provide_fixed_costs,
    provide_gift_done,
    provide_life_goal,
)
from app.features.life.engine.gift import GiftChoiceAction, apply_gift_choice
from app.features.life.engine.month import choice_guard, propose_drawn_events
from app.features.life.engine.section import LifeSection
from app.features.life.engine.start import on_start
from app.features.life.engine.view import (
    AvatarPart,
    EventPart,
    GiftPart,
    LifePart,
    StartPart,
    WellbeingPart,
    build_avatar,
    build_event,
    build_gift,
    build_life,
    build_start,
    build_wellbeing,
)
from app.features.life.seeds import SCENARIOS
from app.shared.engine.kernel import KernelBuilder
from app.shared.engine.selection import EVENT

SECTION_ORDER = 20
START_HOOK_ORDER = 20
LIFE_GOAL_FACT_ORDER = 20
AVATAR_DONE_FACT_ORDER = 25
GIFT_DONE_FACT_ORDER = 30
FIXED_COSTS_FACT_ORDER = 35
CONTENT_FLAGS_FACT_ORDER = 40
EVERYDAY_COSTS_FACT_ORDER = 45
CHOICE_GUARD_ORDER = 20
DRAWN_EVENT_PROPOSER_ORDER = 20


def contribute(builder: KernelBuilder) -> None:
    builder.add_state_section("life", LifeSection, SECTION_ORDER)
    builder.add_start_hook(START_HOOK_ORDER, on_start)
    builder.add_action(AvatarChoiceAction, apply_avatar_choice, starts_next_month=False)
    builder.add_action(GiftChoiceAction, apply_gift_choice, starts_next_month=False)
    builder.add_action(EventChoiceAction, apply_event_choice, starts_next_month=False)
    builder.add_action(StopCostAction, apply_stop_cost, starts_next_month=True)
    builder.add_continue_guard(CHOICE_GUARD_ORDER, choice_guard)
    builder.add_selection_proposer(EVENT, DRAWN_EVENT_PROPOSER_ORDER, propose_drawn_events)
    builder.add_effect_handler(MONEY, MoneyParams, money_possible, apply_money)
    builder.add_effect_handler(MONTHLY_COST, MonthlyCostParams, always_possible, apply_monthly_cost)
    builder.add_effect_handler(FLAG_SET, FlagSetParams, always_possible, apply_flag_set)
    builder.add_effect_handler(FLAG_CLEAR, FlagClearParams, always_possible, apply_flag_clear)
    builder.add_fact("life_goal", LIFE_GOAL_FACT_ORDER, provide_life_goal)
    builder.add_fact("avatar_done", AVATAR_DONE_FACT_ORDER, provide_avatar_done)
    builder.add_fact("gift_done", GIFT_DONE_FACT_ORDER, provide_gift_done)
    builder.add_fact("fixed_costs", FIXED_COSTS_FACT_ORDER, provide_fixed_costs)
    builder.add_fact("content_flags", CONTENT_FLAGS_FACT_ORDER, provide_content_flags)
    builder.add_fact("everyday_costs", EVERYDAY_COSTS_FACT_ORDER, provide_everyday_costs)
    builder.add_view_part("avatar", AvatarPart, build_avatar)
    builder.add_view_part("event", EventPart, build_event)
    builder.add_view_part("gift", GiftPart, build_gift)
    builder.add_view_part("life", LifePart, build_life)
    builder.add_view_part("start", StartPart, build_start)
    builder.add_view_part("wellbeing", WellbeingPart, build_wellbeing)
    for scenario in SCENARIOS:
        builder.add_seed_scenario(scenario)
