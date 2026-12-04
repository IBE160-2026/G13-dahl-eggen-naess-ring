"""The `life` slice's registrations into the kernel (AD-21).

Orders are unique within each point; `backend/tests/kernel_order.txt` lists them.
"""

from app.features.life.engine.avatar import AvatarChoiceAction, apply_avatar_choice
from app.features.life.engine.facts import (
    provide_avatar_done,
    provide_gift_done,
    provide_life_goal,
)
from app.features.life.engine.gift import GiftChoiceAction, apply_gift_choice
from app.features.life.engine.section import LifeSection
from app.features.life.engine.start import on_start
from app.features.life.engine.view import (
    AvatarPart,
    GiftPart,
    LifePart,
    StartPart,
    build_avatar,
    build_gift,
    build_life,
    build_start,
)
from app.shared.engine.kernel import KernelBuilder

SECTION_ORDER = 20
START_HOOK_ORDER = 20
LIFE_GOAL_FACT_ORDER = 20
AVATAR_DONE_FACT_ORDER = 25
GIFT_DONE_FACT_ORDER = 30


def contribute(builder: KernelBuilder) -> None:
    builder.add_state_section("life", LifeSection, SECTION_ORDER)
    builder.add_start_hook(START_HOOK_ORDER, on_start)
    builder.add_action(AvatarChoiceAction, apply_avatar_choice)
    builder.add_action(GiftChoiceAction, apply_gift_choice)
    builder.add_fact("life_goal", LIFE_GOAL_FACT_ORDER, provide_life_goal)
    builder.add_fact("avatar_done", AVATAR_DONE_FACT_ORDER, provide_avatar_done)
    builder.add_fact("gift_done", GIFT_DONE_FACT_ORDER, provide_gift_done)
    builder.add_view_part("avatar", AvatarPart, build_avatar)
    builder.add_view_part("gift", GiftPart, build_gift)
    builder.add_view_part("life", LifePart, build_life)
    builder.add_view_part("start", StartPart, build_start)
