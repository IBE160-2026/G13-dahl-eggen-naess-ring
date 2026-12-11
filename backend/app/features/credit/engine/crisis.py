"""Rule 8's crisis check in `credit` (FR-32a, FR-49, UX-DR26, worked examples 9-11, Story
7.5). Pure.

- **The fact `net_debt_excl_family`** (AD-16): the card's balance, plus the consumer loans
  and payment plans (none yet), less a positive current account and savings, never below 0.
  The BSU and the family loan don't count (rule 8). `triggers.py` reads only this fact for
  the debt trigger, never the `credit` section. *Story 7.3:* when the consumer loan is
  merged, add its outstanding balance to `debt` below (one term); Story 7.8 adds the
  payment plan the same way.
- **The opening recheck** (`crisis_recheck` slot, after rule 1 up to savings interest):
  `triggers.recheck_crisis` with the step's facts. A due month whose triggers are all false
  now is skipped (no stress, no cooldown, the event chosen as usual); otherwise it is a
  crisis month, which starts the cooldown. Story 7.7: a crisis month also gets its run in
  the section (`CrisisRun`), with the money as it opened (`CrisisSnapshot`), which the end
  screen compares with. Its event is picked by the selection step that follows, so the run
  starts with no event (`crisis_month.py` fills it in).
- **The view part `crisis`** (`crisis_view.py` since Story 7.7): `check`, the bank's band
  (and Hjem's above the CTA), built here from the kernel's one check on the after-the-plan
  copy (`ViewContext.crisis_check`), `skipped`, the note in «Denne måneden» while the open
  month's crisis was skipped, and the crisis step and its end screen.

**The band** (`CrisisCheckView.status`):

- `now`: a trigger is true and the next month can be a crisis month, «Krise i <måned> hvis
  du fortsetter nå»;
- `later`: a trigger is true during a cooldown, «Krise i <måned> hvis det fortsatt gjelder
  da», naming the first month after it;
- `last`: month 60 with a trigger that was true at the end of month 59 too (the loss);
- `final`: month 60 with a trigger true now that wasn't at the end of month 59: no crisis
  and no loss, but it holds, and the ending names it (`new_at_last`, FR-41; review of #430);
- `paid`: none of these, and the missed-minimum trigger was true at the end of last month
  and isn't now, «Kortet er betalt»;
- `none`: none of these, «Ingen krise på vei».

For `now` and `later` the sentence names every true trigger in rule 8's order, then the
cooldown line (`later`) or month 59's line (`now` in month 59: the crisis in month 60 is the
last chance). For `last` it names only the triggers that carried over from month 59 (the
loss), then month 60's line; for `final` every true trigger, then its own line. `none` and
`paid` read only their own sentence, so the good band never names a trigger. The texts are
`crisis` library texts; the month is the only placeholder, filled by AD-13's one month
formatter (`format_month`, lower case, with the
year when the month lies in another calendar year than the open one).
"""

from typing import Literal

from pydantic import BaseModel

from app.features.credit.engine.card import credit_section
from app.features.credit.engine.section import CrisisRun, CrisisSnapshot
from app.shared.engine import triggers
from app.shared.engine.content_model import ConfigVersion, LibraryVersion
from app.shared.engine.context import KernelContext
from app.shared.engine.format import format_month, render
from app.shared.engine.ledger import LedgerSection
from app.shared.engine.state import LAST_MONTH, section, with_section
from app.shared.engine.triggers import CrisisCheck, Trigger

CRISIS_TEXTS = "crisis"
CrisisStatus = Literal["none", "paid", "now", "later", "last", "final"]
CrisisTone = Literal["good", "bad"]
_GOOD: frozenset[CrisisStatus] = frozenset({"none", "paid"})


class CrisisCheckView(BaseModel):
    """The crisis check's status row (UX-DR26): at the top of the bank, and on Hjem above
    the CTA unless the status is `none` or `paid`."""

    status: CrisisStatus
    # The band's colour, which repeats what the words say.
    tone: CrisisTone
    # «Ingen krise på vei», «Krise i desember hvis du fortsetter nå», ...
    heading: str
    # The true triggers, then the cooldown, month 59 or month 60 line.
    sentence: str
    # The month a crisis would start (1-60) for `now` and `later`; null otherwise.
    month: int | None
    # The triggers true after the plan, in rule 8's order.
    triggers: list[Trigger]


def net_debt_excl_family(state: BaseModel) -> int:
    """The fact `net_debt_excl_family` (rule 8): card + consumer loans + payment plans −
    max(current, 0) − savings, never below 0; the BSU and the family loan excluded."""
    book = section(state, LedgerSection)
    # The consumer loan's balance (Story 7.3); Story 7.8 adds the payment plan's.
    debt = book.card.amount + book.consumer_loan.amount
    return max(debt - max(book.current.amount, 0) - book.savings.amount, 0)


def snapshot(state: BaseModel) -> CrisisSnapshot:
    """The money now, as a crisis run keeps it (Story 7.7)."""
    book = section(state, LedgerSection)
    card = credit_section(state).card
    return CrisisSnapshot(
        current=book.current.amount,
        savings=book.savings.amount,
        card=book.card.amount,
        overdue=card.overdue if card is not None else 0,
        net_debt=net_debt_excl_family(state),
    )


def apply_crisis_recheck[S: BaseModel](state: S, ctx: KernelContext, month: int) -> S:
    """The `crisis_recheck` step: the opening recheck of a due crisis month (rule 8), and
    the crisis month's run with the money as it opened (Story 7.7)."""
    state = triggers.recheck_crisis(state, ctx.facts, ctx.config, month)
    if triggers.crisis_in(state, month) is None:
        return state
    credit = credit_section(state)
    run = CrisisRun(month=month, start=snapshot(state))
    return with_section(state, credit.model_copy(update={"crises": (*credit.crises, run)}))


def status_for(state: BaseModel, check: CrisisCheck, month: int) -> CrisisStatus:
    """The band's status in open month `month` (see the module's list)."""
    if month >= LAST_MONTH:
        if check.loss:
            return "last"
        if check.true:
            # A trigger new in month 60: no crisis and no loss, but it holds (FR-41).
            return "final"
    elif check.true:
        return "now" if check.month == month + 1 else "later"
    record = triggers.at_month_end(state, month - 1)
    if record is not None and "missed_minimum" in record.true:
        if "missed_minimum" not in check.true:
            return "paid"
    return "none"


def _text(library: LibraryVersion, key: str, month: str = "") -> str:
    return render(library.text(CRISIS_TEXTS, key).text, {"month": month})


def _sentence(library: LibraryVersion, status: CrisisStatus, check: CrisisCheck, named: str) -> str:
    if status in _GOOD:
        return _text(library, f"sentence.{status}")
    shown = check.loss if status == "last" else check.true
    parts = [_text(library, f"trigger.{trigger}") for trigger in shown]
    if status == "later":
        parts.append(_text(library, "line.cooldown"))
    elif status == "now" and check.month == LAST_MONTH:
        parts.append(_text(library, "line.month_59", named))
    elif status == "last":
        parts.append(_text(library, "line.month_60"))
    elif status == "final":
        parts.append(_text(library, "line.final"))
    return " ".join(parts)


def build_check(
    state: BaseModel,
    library: LibraryVersion,
    config: ConfigVersion,
    check: CrisisCheck,
    month: int,
) -> CrisisCheckView:
    """The band for open month `month` from the kernel's check on the after-the-plan copy
    (December's: after the BSU deduction too)."""
    status = status_for(state, check, month)
    named = check.month if status in ("now", "later") else None
    start_year = config.figures.start_year.value
    name = format_month(named, open_month=month, start_year=start_year) if named else ""
    heading = _text(library, f"check.{status}", name)
    return CrisisCheckView(
        status=status,
        tone="good" if status in _GOOD else "bad",
        heading=heading,
        sentence=_sentence(library, status, check, name),
        month=named,
        triggers=list(check.true),
    )
