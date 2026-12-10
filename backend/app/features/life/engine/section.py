"""The `life` slice's section of the state (AD-21). Pure."""

from pydantic import BaseModel, ConfigDict

from app.shared.engine.content_model import LifeGoal


class RecurringCost(BaseModel):
    """A monthly cost an option started (Story 2.5): stored at the pick, charged by
    `money`'s everyday-cost step from `from_month` on, under the choice's cause (Story
    3.3). `stopped_month` is the month the player stopped it in from the bank: that
    month's charge stays, and none follows. A document from before 3.3 has none."""

    model_config = ConfigDict(frozen=True)

    amount: int
    card_payable: bool
    binding_months: int
    cause: str
    from_month: int
    stopped_month: int | None = None


class LifeSection(BaseModel):
    """The player's life goal, set by the start (FR-9), the avatar look (FR-10), the
    pengegave (FR-11), and what event options started or changed (Story 2.5).

    `gift_amount` is copied from the draw store when the start draws it, so the view
    never reads the draw store (AD-13). `look` is stored only by `avatar_choice`; while
    it is None the view shows the default look `look-1`. `costs` holds the monthly costs
    in the order they started, and `flags` the content flags that are set, sorted.
    """

    model_config = ConfigDict(frozen=True)

    life_goal: LifeGoal | None = None
    look: str | None = None
    gift_amount: int | None = None
    gift_done: bool = False
    costs: list[RecurringCost] = []
    flags: list[str] = []
