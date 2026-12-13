"""The «Forenklet» disclosures on screen now (FR-40, UX-DR28, Story 9.3). Pure.

A disclosure is active while its mechanism is on screen: the trigger table below names,
for each disclosure that has a mechanism in the game today, the screen it shows on and
when it is active. Each trigger reads only `app.shared`: the facts, the view-row slots,
the ledger, the wellbeing section, the stored selection, the library and the FR-18 unlock
table. A disclosure stays active
for as long as its mechanism is there, so a note left without «Skjønner» shows again the
next time; it is never marked as seen by showing it.

The part lists every active disclosure, in table order, with its screen, the note's label,
its short title from `lists.yaml`'s `disclosure_groups`, its text (`texts/` kind
`disclosure`, key `d<n>`) and `seen`, read from the account's record (`seen_disclosure_ids`,
the kernel's `seen_disclosures` table, FR-43). The frontend shows the first unseen one of a
screen as the note and keeps the seen ones behind the (i) beside the heading.

D10 (the first licence offer: the moped licence's FR-18 row opens in month 13, Story 8.2)
and D11 (the card opens in month 37, Story 7.1; the brief: when the card opens, not when its
message arrives) sit on the bank, where the licence's open option and the card panel are.
D8 (the moped's resale value) and D9 (its insurance and fuel) sit on the bank too, where the
owned moped's row shows its value and the month's entries its running costs (Story 8.3): D8
while the fact `owns_moped` is true, D9 while the open month has a running cost (`costs`)
booked under a moped buy's cause (a choice record of kind `option` on `moped`, option 0),
so from the month after the buy through the sale month.

D4 (credit approval) sits on the bank after D11, from the month the card's or the loan's
FR-18 row opens (month 37, Stories 7.1 and 7.3), as D11 does: the card and the loan are
offered on the bank from then. D4 has no «shown first when» in the brief and covers both, so
it follows the card or the loan. D21 (the consumer loan) and D5 (its rate) follow it from the
month the loan's offer message M-130 is due (its row's first offer month, 49; #497, so month
37 doesn't bring four notes in a row), or earlier while a consumer loan runs
(`has_consumer_loan`), so a loan taken from the bank before the message still gets them.
D20 (the payment plan) sits on its own screen, `crisis`: the crisis step is the only place
the plan is offered (Story 7.8), a Hjem gate that hides the hub, so D20 is active while the
step offers «Del opp hele kortgjelden».
The trigger (`_Now.plan_offered`) reads `credit`'s fact `payment_plan_offered` (#498: the
step's own rule, so it cannot drift) and checks the stored event's text for the option,
content's part; it never imports `credit` (AD-21). D7 (family loans, #419) sits on the bank
after them, while `credit`'s fact `has_family_loan` is true: family lends only when the
player asks and its drawn answer lends (FR-27), so the first loan running is the first time
family has offered one, and the bank's family-loan row shows its 0 % and fixed instalment,
which D7 simplifies. Like D8, it reads a fact, never `credit`'s section (AD-13, AD-16).
D2, D6 and D1 have no «shown first when» in the brief, so each sits on the screen that
shows its figure; D19 sits on the bank, where the negative balance shows, and D17 sits on
the hub, where the first session lands.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Literal, cast

from pydantic import BaseModel

from app.shared.engine.choices import ChoicesSection
from app.shared.engine.content_model import (
    MOPED_BUY_OPTION,
    MOPED_GIFT_OPTION,
    MOPED_OPTION,
    CrisisEvent,
    LifeGoal,
    UnlockOption,
    disclosure_label,
    disclosure_text,
)
from app.shared.engine.context import ViewContext
from app.shared.engine.ledger import SAVINGS_COVER, SYSTEM, LedgerSection, choice_cause
from app.shared.engine.selection import crisis_item
from app.shared.engine.state import GameCore, section
from app.shared.engine.unlocks import has_been_offered, has_opened, row_for
from app.shared.engine.view import HUB_SUMMARY
from app.shared.engine.wellbeing import WellbeingSection

# The screens a disclosure sits on; `crisis` is the crisis step on Hjem (Story 7.7).
DisclosureScreen = Literal["hub", "plan", "bank", "job", "recap", "ending", "crisis"]


class ExplainDisclosure(BaseModel):
    """One active «Forenklet» disclosure (Story 9.3, UX-DR28)."""

    # The D-number, `D1`-`D26`: what `POST /api/disclosures/seen` takes.
    id: str
    # The screen whose heading it sits under.
    screen: DisclosureScreen
    # «Forenklet».
    label: str
    # Its short title on «Om tallene» («Kveldene»).
    title: str
    text: str
    # True when the account has seen it (on any device, in any life, FR-43).
    seen: bool


@dataclass(frozen=True, slots=True)
class _Now:
    """What the triggers read, gathered once."""

    vctx: ViewContext
    core: GameCore
    book: LedgerSection
    wellbeing: WellbeingSection
    choices: ChoicesSection

    @property
    def past_gift(self) -> bool:
        """An active life past the pengegave: the first session's screens are open."""
        return self.core.status == "active" and bool(self.vctx.facts["gift_done"])

    def fact(self, name: str) -> bool:
        return bool(self.vctx.facts[name])

    def ever(self, flow_class: str, part: str) -> bool:
        """Whether any month, the open one included, has a total above 0 for the pair."""
        months = [self.book.totals, *(closed.totals for closed in self.book.closed)]
        return any(totals.get(flow_class, {}).get(part, 0) > 0 for totals in months)

    def offered(self, option: UnlockOption) -> bool:
        """Whether the first offer message of `option`'s FR-18 row is due by the open month
        (#497); `opened` for a row with no offer months."""
        config = self.vctx.config
        if config is None:
            return False
        goal = cast("LifeGoal | None", self.vctx.facts["life_goal"])
        row = row_for(config, option, goal)
        return row is not None and has_been_offered(row, self.core.current_month)

    def opened(self, option: UnlockOption) -> bool:
        """Whether the FR-18 row of `option` has opened by the open month."""
        config = self.vctx.config
        if config is None:
            return False
        goal = cast("LifeGoal | None", self.vctx.facts["life_goal"])
        row = row_for(config, option, goal)
        return row is not None and has_opened(row, self.core.current_month)

    @property
    def loan_offered(self) -> bool:
        """D21 and D5 (#497): M-130 is due, or a consumer loan runs."""
        return self.offered("consumer_loan") or self.fact("has_consumer_loan")

    @property
    def wellbeing_changed(self) -> bool:
        totals = [*self.wellbeing.choice_totals.values(), *self.wellbeing.rule_totals.values()]
        return any(total.stress or total.social for total in totals)

    @property
    def moped_costs(self) -> bool:
        """An open-month running cost (insurance or fuel) booked under the cause of a moped
        bought or taken as a gift (Story 8.4)."""
        buys = {
            choice_cause(record.seq)
            for record in self.choices.records
            if record.kind == "option"
            and record.event_id == MOPED_OPTION
            and record.option in (MOPED_BUY_OPTION, MOPED_GIFT_OPTION)
        }
        return any(entry.cause in buys and entry.part == "costs" for entry in self.book.entries)

    @property
    def plan_offered(self) -> bool:
        """The open crisis step offers the payment plan (Story 7.8, FR-32b, #498): `credit`'s
        fact `payment_plan_offered` (a crisis is open, the card owes something, no plan runs,
        the first instalment lands by month 60) and its stored event has the plan's text,
        content's part, which a fact provider cannot read."""
        if not self.fact("payment_plan_offered"):
            return False
        state, library = self.vctx.state, self.vctx.content
        stored = crisis_item(state, self.core.current_month) if state is not None else None
        if stored is None or library is None:
            return False
        event = library.events.get(stored.id)
        return (
            isinstance(event, CrisisEvent) and event.engine_options.text("payment_plan") is not None
        )

    @property
    def covered(self) -> bool:
        """An open-month entry booked by the automatic transfer from savings (FR-45)."""
        cause = f"{SYSTEM}:{SAVINGS_COVER}"
        return any(entry.cause == cause for entry in self.book.entries)


# The trigger table, in display order within each screen: (id, screen, when active).
TRIGGERS: tuple[tuple[str, DisclosureScreen, Callable[[_Now], bool]], ...] = (
    # The first session.
    ("D17", "hub", lambda now: now.past_gift),
    # The first month summary.
    ("D23", "hub", lambda now: bool(now.vctx.rows.get(HUB_SUMMARY))),
    # The first wellbeing change.
    ("D16", "hub", lambda now: now.wellbeing_changed),
    # The first month plan.
    ("D26", "plan", lambda now: now.past_gift),
    # The bank shows the rates in any life.
    ("D6", "bank", lambda now: True),
    ("D24", "bank", lambda now: now.fact("has_bsu") or now.fact("bsu_closed")),
    ("D3", "bank", lambda now: now.fact("has_bsu")),
    ("D22", "bank", lambda now: now.book.bsu.amount > 0 or now.fact("bsu_closed")),
    ("D18", "bank", lambda now: now.covered),
    ("D19", "bank", lambda now: now.book.current.amount < 0),
    # The first wage.
    ("D25", "bank", lambda now: now.ever("in", "wage")),
    ("D1", "bank", lambda now: now.ever("tax", "tax")),
    # The first licence offer (Story 8.2).
    ("D10", "bank", lambda now: now.opened("moped_licence")),
    # The player owns a moped, and its first running cost (Story 8.3).
    ("D8", "bank", lambda now: now.fact("owns_moped")),
    ("D9", "bank", lambda now: now.moped_costs),
    # The card opens in month 37 (Story 7.1), not when its message arrives.
    ("D11", "bank", lambda now: now.opened("credit_card")),
    # Credit approval, for the card and the loan, from month 37 (Story 7.3); then the loan
    # and its rate when M-130 is due (month 49, #497), or once a loan runs.
    ("D4", "bank", lambda now: now.opened("credit_card") or now.opened("consumer_loan")),
    ("D21", "bank", lambda now: now.loan_offered),
    ("D5", "bank", lambda now: now.loan_offered),
    # A family loan runs (Story 7.4, #419): family has lent, and the bank shows the loan.
    ("D7", "bank", lambda now: now.fact("has_family_loan")),
    # The first job offer.
    ("D12", "job", lambda now: now.opened("part_time_job")),
    ("D2", "job", lambda now: now.opened("part_time_job")),
    ("D13", "job", lambda now: now.opened("full_time_job")),
    # The note renders only on the recap.
    ("D14", "recap", lambda now: True),
    # The first ending summary.
    ("D15", "ending", lambda now: now.core.status == "completed"),
    # The crisis step offers the payment plan (Story 7.8).
    ("D20", "crisis", lambda now: now.plan_offered),
)


def _titles(vctx: ViewContext) -> Mapping[str, str]:
    library = vctx.content
    if library is None:
        return {}
    groups = library.lists.disclosure_groups
    return {item.id: item.title for group in groups for item in group.items}


def build_disclosures(vctx: ViewContext) -> list[ExplainDisclosure]:
    """Every active disclosure, in table order; empty with no playthrough."""
    state, library = vctx.state, vctx.content
    if state is None or library is None:
        return []
    now = _Now(
        vctx=vctx,
        core=section(state, GameCore),
        book=section(state, LedgerSection),
        wellbeing=section(state, WellbeingSection),
        choices=section(state, ChoicesSection),
    )
    titles = _titles(vctx)
    label = disclosure_label(library)
    return [
        ExplainDisclosure(
            id=id,
            screen=screen,
            label=label,
            title=titles.get(id, id),
            text=disclosure_text(library, id),
            seen=id in vctx.seen_disclosure_ids,
        )
        for id, screen, active in TRIGGERS
        if active(now)
    ]
