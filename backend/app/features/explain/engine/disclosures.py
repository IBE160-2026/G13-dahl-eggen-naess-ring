"""The «Forenklet» disclosures on screen now (FR-40, UX-DR28, Story 9.3). Pure.

A disclosure is active while its mechanism is on screen: the trigger table below names,
for each disclosure that has a mechanism in the game today, the screen it shows on and
when it is active. Each trigger reads only `app.shared`: the facts, the view-row slots,
the ledger, the wellbeing section and the FR-18 unlock table. A disclosure stays active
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
D4, D5, D7, D8, D9, D20 and D21 have no trigger yet: loans, payment plans, family loans and
owning a moped come with later stories of Epics 7 and 8, and the story that builds each
mechanism adds its row (Story 8.3 adds D8 and D9 on `owns_moped`). They are on «Om tallene»
meanwhile. D2, D6 and D1 have
no «shown first when» in the brief, so each sits on the screen that shows its figure; the
crisis step has no screen yet, so D19 sits on the bank, and D17 sits on the hub, where the
first session lands.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Literal, cast

from pydantic import BaseModel

from app.shared.engine.content_model import (
    LifeGoal,
    UnlockOption,
    disclosure_label,
    disclosure_text,
)
from app.shared.engine.context import ViewContext
from app.shared.engine.ledger import SAVINGS_COVER, SYSTEM, LedgerSection
from app.shared.engine.state import GameCore, section
from app.shared.engine.unlocks import has_opened, row_for
from app.shared.engine.view import HUB_SUMMARY
from app.shared.engine.wellbeing import WellbeingSection

DisclosureScreen = Literal["hub", "plan", "bank", "job", "recap", "ending"]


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

    def opened(self, option: UnlockOption) -> bool:
        """Whether the FR-18 row of `option` has opened by the open month."""
        config = self.vctx.config
        if config is None:
            return False
        goal = cast("LifeGoal | None", self.vctx.facts["life_goal"])
        row = row_for(config, option, goal)
        return row is not None and has_opened(row, self.core.current_month)

    @property
    def wellbeing_changed(self) -> bool:
        totals = [*self.wellbeing.choice_totals.values(), *self.wellbeing.rule_totals.values()]
        return any(total.stress or total.social for total in totals)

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
    # The card opens in month 37 (Story 7.1), not when its message arrives.
    ("D11", "bank", lambda now: now.opened("credit_card")),
    # The first job offer.
    ("D12", "job", lambda now: now.opened("part_time_job")),
    ("D2", "job", lambda now: now.opened("part_time_job")),
    ("D13", "job", lambda now: now.opened("full_time_job")),
    # The note renders only on the recap.
    ("D14", "recap", lambda now: True),
    # The first ending summary.
    ("D15", "ending", lambda now: now.core.status == "completed"),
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
