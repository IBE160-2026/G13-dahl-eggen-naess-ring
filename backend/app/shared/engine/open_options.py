"""Whether an open option is taken (FR-48, Stories 5.4 and 9.5). Pure.

`phone`'s option status and `explain`'s savings target both ask it, so it lives here (the
rule of two, AD-21). An option is taken when its FR-48 rule says so:

- a `once` or `one_card` option is spent by an earlier `option` choice record for it;
- any option is taken while its item's `held_flag` (a derived flag, AD-16) is set, so a
  `one_at_a_time` option (a job, the moped) is open again once it isn't held, and a gift
  that sets the flag with no choice record (the car licence, Story 8.5) counts too.

What can pay an option (`money_for`, FR-45, rule 13) lives here too: `phone`'s missing
money and `explain`'s savings-target progress must agree on it.

A paid purchase's confirm sheet (#382, EXPERIENCE «Open options») lives here too, since
`phone`'s open options and `belongings`' moped rows both carry it: every row that costs
money asks once before it is sent, and one that costs nothing goes at once. The sheet's
texts are the library's kind `money` (the bank's); its figures come from `format_kroner`.
Which account pays follows `ledger.pay`'s row `choice`: the current account first, savings
covering what it lacks (FR-45).
"""

from collections.abc import Mapping

from pydantic import BaseModel

from app.shared.engine import goals, ledger
from app.shared.engine.choices import ChoicesSection
from app.shared.engine.content_model import LibraryVersion, OpenOption
from app.shared.engine.format import format_kroner, render
from app.shared.engine.state import section

PURCHASE_TEXTS = "money"

# The rules whose option is spent once it has been taken (FR-48).
SPENT_RULES = frozenset({"once", "one_card"})
# The options bought after debt (rule 13): goal 3's experience is refused while
# `goals.available_money` (current account plus savings, less debt) is below its price.
AFTER_DEBT_OPTIONS: frozenset[str] = frozenset({"experience"})


def taken_before(state: BaseModel, option: str) -> bool:
    """Whether an earlier `option` choice record took `option` in this playthrough."""
    return any(
        record.kind == "option" and record.event_id == option
        for record in section(state, ChoicesSection).records
    )


def held(item: OpenOption, facts: Mapping[str, object]) -> bool:
    """Whether the item's held flag is set now."""
    return item.held_flag is not None and bool(facts.get(item.held_flag))


def option_taken(state: BaseModel, item: OpenOption, facts: Mapping[str, object]) -> bool:
    """Whether `item` is taken now: spent by its FR-48 rule, or held."""
    spent = item.rule in SPENT_RULES and taken_before(state, item.id)
    return spent or held(item, facts)


def money_for(state: BaseModel, option: str) -> int:
    """What can pay `option` (FR-45, rule 13): available money after debt for the
    experience, else the current account plus savings. Never the card."""
    if option in AFTER_DEBT_OPTIONS:
        return goals.available_money(state)
    return ledger.money_for_choices(state)


class PurchaseConfirmView(BaseModel):
    """A paid purchase's confirm sheet (#382): what the sheet shows before the row's action
    is sent."""

    # «Vil du kjøpe dette?».
    heading: str
    # The price line with the name, which account pays, and that it can't be undone.
    lines: list[str]
    # The sheet's purchase button: the row's own label («Kjøp opplevelsen»).
    confirm_label: str


def _purchase_text(
    library: LibraryVersion, key: str, params: Mapping[str, str] | None = None
) -> str:
    return render(library.text(PURCHASE_TEXTS, f"purchase.{key}").text, params or {})


def purchase_confirm(
    state: BaseModel, library: LibraryVersion, name: str, price: int | None, label: str
) -> PurchaseConfirmView | None:
    """The confirm sheet for buying `name` at `price` now; None for a row that costs
    nothing, which is taken at once."""
    if not price or price <= 0:
        return None
    from_current = min(max(section(state, ledger.LedgerSection).current.amount, 0), price)
    from_savings = price - from_current
    if not from_savings:
        paid_by = _purchase_text(library, "from_current")
    elif not from_current:
        paid_by = _purchase_text(library, "from_savings")
    else:
        paid_by = _purchase_text(
            library,
            "from_both",
            {"current": format_kroner(from_current), "savings": format_kroner(from_savings)},
        )
    return PurchaseConfirmView(
        heading=_purchase_text(library, "heading"),
        lines=[
            _purchase_text(library, "price", {"option": name, "amount": format_kroner(price)}),
            paid_by,
            _purchase_text(library, "final"),
        ],
        confirm_label=label,
    )
