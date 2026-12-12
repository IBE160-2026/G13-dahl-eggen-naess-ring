"""The crisis month (FR-32b, FR-32c, FR-31, FR-27, rule 8, Story 7.7). Pure.

**The run.** The opening recheck (`crisis.apply_crisis_recheck`) makes a `CrisisRun` for a
crisis month, with the money as it opened. The selection step that follows picks the
crisis event (`propose_crisis`, kind `crisis`, first in `EVENT_ORDER`) and stores it in
`selection.crisis`, never as the month's event. The run is open (the fact `crisis_open`,
`pending` `crisis_step`) while it exists for the open month, the selection stored a crisis
event for it, and it hasn't ended. With no crisis event at all (none fits, not even a
`general` one) the month opens as an ordinary one: the run never opens, and no crisis stress
comes (rule 12 reads `selection.crisis`); the content check's report names the gap.

**The event** (`propose_crisis`): the crisis events of the pinned library whose age range
holds the month and whose trigger is the most urgent true trigger at the opening recheck
(rule 8's order), else the next true one, else `general`. Among them it keeps those seen
longest ago: never in a crisis run first, else the ones whose last run is the oldest. The
selection step draws one of them under its own key and stores the draw (AD-6).

**A step** `crisis_choice{option}` refuses `wrong_step` while the start's setup steps are
open or no crisis is open, and `invalid_option` for an option not offered now. The options
(`step_options`) come from the kernel's crisis-option providers (`ctx.crisis_options`:
`belongings`' sale, `work`'s extra shifts and job, `money`'s lower spending level and BSU
withdrawal) and `credit`'s own: `payment_plan` (Story 7.8: the card owes something and no
plan runs; it lands the month after, so it is hidden in month 60), `card_off` (card use is
on), `ask_family` and `ignore` (always, FR-32b; unlike the card warning, asking family is
offered in month 60 too). A
duplicate id from two providers is a `KernelError`. An option is offered when the event has
its text, it is possible now, and it lands by month 60 (FR-32b), in the fixed list's order;
the last two are one predicate (`offerable`). The fact `payment_plan_offered` (order 122,
#498) is that predicate for `payment_plan` while a crisis is open, so `explain`'s D20 reads
credit's rule instead of mirroring it; the event's text stays the reader's part.
Taking one:

- `ignore` ends the crisis `ignored` at once;
- `ask_family` asks family for what is owed (`owed`) over config's `family_loan_months`
  (`family.ask`, source the crisis event's id) and moves the answer's money under
  `system:family` (`take_money`). Asked again in the same crisis, it shows the stored
  answer, moves nothing and uses no step (FR-27);
- `payment_plan` moves the whole card balance into a payment plan and blocks the card
  (`plan.start_plan`, Story 7.8);
- `card_off` turns card use off;
- any other applies its provider's effect through `effects.apply_effects`. The handlers book
  under their own causes (the sale and the job make their own choice records), so the
  cause passed is unused.

Each step is appended to the run (`CrisisStep`). The crisis step itself makes no choice
record (an AD-9 deviation, recorded in the spine): the underlying actions keep their own, so
«Hvorfor?», the ending and `explain` never meet a record whose id is a crisis event.

**After every slice action** (`after_crisis_action`, the kernel's after-action hook, order
10): in a crisis month whose event is stored, the run gets its event id and version the
first time; then, while the run is open, rule 8's money-in order (FR-32b): money arriving
has already filled a negative current account (the ledger fills a deficit first), so what
the current account holds above 0 pays the card's overdue minimums (`min(current,
overdue)`, `internal/transfer` under `system:card_payment`, as `pay_card`, marking the card
`paid_down` when it leaves nothing owed, A-21, #414); then the recheck: no trigger true
ends it `solved`, else three steps taken end it `used_up` (FR-32c). Continue is refused
while it is open by `life`'s `choice_guard` (`pending` isn't `none`): `409 cannot_continue`
with the reason `crisis_step`.

An ended run (solved, ignored, used up) is left alone: an ignored crisis never pays the card.

**Owed** (`owed`): what money arriving must bring to clear the triggers now, in whole kroner:
what the current account is below 0, then the larger of the card's overdue amount and net
debt above rule 8's debt line (rounded down, since net debt is whole kroner and must come
to the line or under it). Not their sum: every krone above 0 lowers net debt by one and can
also pay the overdue minimum.
"""

import math
from collections.abc import Mapping, Sequence
from typing import Literal, cast

from pydantic import BaseModel

from app.features.credit.engine.card import CARD_PAYMENT_CAUSE, credit_section, marked_paid_down
from app.features.credit.engine.crisis import net_debt_excl_family
from app.features.credit.engine.facts import card_minimum_missed_months
from app.features.credit.engine.family import FAMILY_CAUSE, ask, stored_answer, take_money
from app.features.credit.engine.plan import crisis_option as plan_option
from app.features.credit.engine.plan import start_plan
from app.features.credit.engine.section import CrisisRun, CrisisStep
from app.shared.engine import ledger, triggers
from app.shared.engine.actions import ActionModel
from app.shared.engine.content_model import ConfigVersion, CrisisEvent, LibraryVersion
from app.shared.engine.context import KernelContext
from app.shared.engine.crisis_options import CRISIS_OPTION_IDS, CrisisOption, CrisisOptionId
from app.shared.engine.effects import apply_effects
from app.shared.engine.kernel import KernelError
from app.shared.engine.ledger import LedgerSection
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.selection import Candidate, StoredItem, crisis_item
from app.shared.engine.state import LAST_MONTH, GameCore, age_in_months, section, with_section

# FR-32c: a crisis month ends after its third step.
CRISIS_STEPS_MAX = 3
# The fallback trigger after rule 8's true ones (FR-32b).
GENERAL = "general"
# The cause passed to an option's effect: unused, since every crisis handler books under
# its own cause (the BSU withdrawal's, or the choice record the sale or the job makes).
EFFECT_CAUSE = ledger.system_cause("transfer")


class CrisisChoiceAction(ActionModel):
    """Take crisis option `option` in the open crisis month's step. An option outside the
    fixed list, null or omitted is `422 invalid_input` at the request."""

    type: Literal["crisis_choice"]
    option: CrisisOptionId


# --- the run ---------------------------------------------------------------------------------


def run_for(state: BaseModel, month: int) -> CrisisRun | None:
    """The crisis run of `month`, or None."""
    return next((run for run in credit_section(state).crises if run.month == month), None)


def _open_run(state: BaseModel) -> CrisisRun | None:
    month = section(state, GameCore).current_month
    run = run_for(state, month)
    if run is None or run.ended is not None or crisis_item(state, month) is None:
        return None
    return run


def crisis_open(state: BaseModel) -> bool:
    """The fact `crisis_open` (Story 7.7): the open month's crisis waits for its steps."""
    return _open_run(state) is not None


def ended_run(state: BaseModel) -> CrisisRun | None:
    """The open month's crisis run once it ended, else None."""
    month = section(state, GameCore).current_month
    run = run_for(state, month)
    if run is None or run.ended is None or crisis_item(state, month) is None:
        return None
    return run


def _with_run[S: BaseModel](state: S, run: CrisisRun) -> S:
    credit = credit_section(state)
    crises = tuple(run if old.month == run.month else old for old in credit.crises)
    return with_section(state, credit.model_copy(update={"crises": crises}))


def crisis_event(library: LibraryVersion, stored: StoredItem) -> CrisisEvent:
    """The stored crisis event from the pinned library; anything else is a broken state."""
    event = library.event(stored.id)
    if not isinstance(event, CrisisEvent):
        raise ValueError(f"the selection stored {stored.id} as the crisis, which isn't one")
    return event


# --- owed ------------------------------------------------------------------------------------


def owed(state: BaseModel, facts: Mapping[str, object], config: ConfigVersion) -> int:
    """What clears rule 8's triggers now, in whole kroner (see the module's «Owed»)."""
    current = section(state, LedgerSection).current.amount
    card = credit_section(state).card
    overdue = card.overdue if card is not None else 0
    line = math.floor(triggers.debt_line(facts, config))
    # Money arriving first lifts a negative current account (net debt unchanged), then both
    # pays the overdue minimum and lowers net debt by what it brings, so the overdue and the
    # debt above the line share the rest: the larger of them, never their sum (review of
    # spec 7.7).
    excess = max(net_debt_excl_family(state) - line, 0)
    return max(-current, 0) + max(overdue, excess)


# --- the event ------------------------------------------------------------------------------


def _last_seen(state: BaseModel, month: int) -> dict[str, int]:
    """Each crisis event's last run before `month`."""
    seen: dict[str, int] = {}
    for run in credit_section(state).crises:
        if run.event_id is not None and run.month < month:
            seen[run.event_id] = max(seen.get(run.event_id, 0), run.month)
    return seen


def propose_crisis(state: BaseModel, ctx: KernelContext, month: int) -> list[Candidate]:
    """The crisis events that may be `month`'s crisis (see the module's «The event»)."""
    crisis = triggers.crisis_in(state, month)
    if crisis is None:
        return []
    age = age_in_months(month)
    fitting = [
        event
        for event in ctx.content.crisis_events
        if event.age.from_months <= age <= event.age.to_months
    ]
    for trigger in (*crisis.true, GENERAL):
        chosen = [event for event in fitting if event.trigger == trigger]
        if chosen:
            break
    else:
        return []
    seen = _last_seen(state, month)
    never = [event for event in chosen if event.id not in seen]
    if not never:
        oldest = min(seen[event.id] for event in chosen)
        never = [event for event in chosen if seen[event.id] == oldest]
    return [Candidate(id=event.id, version=event.version) for event in never]


# --- the options ----------------------------------------------------------------------------


def _own_options(state: BaseModel, month: int) -> list[CrisisOption]:
    card = credit_section(state).card
    return [
        # Story 7.8: the whole card balance into a payment plan, from the month after.
        plan_option(state, month),
        CrisisOption(id="card_off", possible=card is not None and card.use_on, lands_month=month),
        # FR-32b: asking family is always offered, also in month 60 (its money lands now).
        CrisisOption(id="ask_family", possible=True, lands_month=month),
        CrisisOption(id="ignore", possible=True, lands_month=month),
    ]


def all_options(state: BaseModel, ctx: object, month: int) -> list[CrisisOption]:
    """Every crisis option, possible or not, in the fixed list's order; `ctx` is a
    `KernelContext` or the `ViewContext`, both with `crisis_options`."""
    found: list[CrisisOption] = []
    providers = cast(Sequence, getattr(ctx, "crisis_options", ()))
    for provide in providers:
        found += provide(state, ctx)
    found += _own_options(state, month)
    ids = [option.id for option in found]
    for option_id in ids:
        if ids.count(option_id) > 1:
            raise KernelError(f"two crisis-option providers offer {option_id!r}")
    return sorted(found, key=lambda option: CRISIS_OPTION_IDS.index(option.id))


def offerable(option: CrisisOption) -> bool:
    """The engine's part of offering an option: possible now and lands by month 60 (FR-32b).
    The event's text is the other part; `step_options` and `payment_plan_offered` share
    this one predicate, so they cannot drift."""
    return option.possible and option.lands_month <= LAST_MONTH


def step_options(
    state: BaseModel, ctx: object, event: CrisisEvent, month: int
) -> list[CrisisOption]:
    """The options a step offers now: the event has the text, possible, lands by month 60."""
    return [
        option
        for option in all_options(state, ctx, month)
        if event.engine_options.text(option.id) is not None and offerable(option)
    ]


def payment_plan_offered(state: BaseModel) -> bool:
    """The fact `payment_plan_offered` (#498): a crisis is open and its step may offer
    «Del opp hele kortgjelden» (the card owes something, no plan runs, the first instalment
    lands by month 60). Whether the stored event has the option's text is content, so the
    reader checks that part (`explain`'s D20)."""
    month = section(state, GameCore).current_month
    return crisis_open(state) and offerable(plan_option(state, month))


def family_answered(state: BaseModel, event_id: str, month: int) -> bool:
    """Family was asked in this crisis already (its answer is stored)."""
    return stored_answer(state, month, event_id) is not None


# --- the step --------------------------------------------------------------------------------


def apply_crisis_choice[S: BaseModel](
    state: S, action: CrisisChoiceAction, ctx: KernelContext
) -> S:
    if not ctx.facts["gift_done"]:
        raise ActionRefused("wrong_step")
    run = _open_run(state)
    month = section(state, GameCore).current_month
    stored = crisis_item(state, month)
    if run is None or stored is None:
        raise ActionRefused("wrong_step")
    event = crisis_event(ctx.content, stored)
    offered = {option.id: option for option in step_options(state, ctx, event, month)}
    chosen = offered.get(action.option)
    if chosen is None:
        raise ActionRefused("invalid_option")

    # Every refusal is above; the writes follow.
    if chosen.id == "ask_family":
        if family_answered(state, event.id, month):
            # FR-27: the same answer again, no money and no step.
            return state
        state, answer = ask(
            state,
            ctx,
            source=event.id,
            need=max(owed(state, ctx.facts, ctx.config), 1),
            months=ctx.config.figures.family_loan_months.value,
        )
        state = take_money(state, answer, FAMILY_CAUSE)
    elif chosen.id == "payment_plan":
        state = start_plan(state, ctx, month)
    elif chosen.id == "card_off":
        credit = credit_section(state)
        if credit.card is not None:
            card = credit.card.model_copy(update={"use_on": False})
            state = with_section(state, credit.model_copy(update={"card": card}))
    elif chosen.effect is not None:
        state, _ = apply_effects(state, [chosen.effect], EFFECT_CAUSE, ctx)
    run = run_for(state, month) or run
    step = CrisisStep(option=chosen.id, month=month)
    update: dict[str, object] = {"steps": (*run.steps, step)}
    if chosen.id == "ignore":
        update["ended"] = "ignored"
    return _with_run(state, run.model_copy(update=update))


# --- after every slice action ---------------------------------------------------------------


def _pay_overdue[S: BaseModel](state: S) -> S:
    """Rule 8's money-in order (FR-32b): what the current account holds above 0 pays the
    card's overdue minimums."""
    credit = credit_section(state)
    card = credit.card
    book = section(state, LedgerSection)
    if card is None or card.overdue <= 0 or book.current.amount <= 0:
        return state
    amount = min(book.current.amount, card.overdue, book.card.amount)
    if amount <= 0:
        return state
    state = ledger.pay(
        state,
        amount,
        cause=CARD_PAYMENT_CAUSE,
        flow_class="internal",
        part="transfer",
        row="card",
    )
    overdue = card.overdue - amount
    missed = card.missed_months if overdue else 0
    card = card.model_copy(update={"overdue": overdue, "missed_months": missed})
    card = marked_paid_down(state, card)
    return with_section(state, credit_section(state).model_copy(update={"card": card}))


def after_crisis_action[S: BaseModel](state: S, action: BaseModel, ctx: KernelContext) -> S:
    """The after-action hook (see the module's «After every slice action»)."""
    month = section(state, GameCore).current_month
    run = run_for(state, month)
    stored = crisis_item(state, month)
    if run is None or stored is None:
        return state
    if run.event_id is None:
        run = run.model_copy(update={"event_id": stored.id, "version": stored.version})
        state = _with_run(state, run)
    if run.ended is not None:
        # Ended (solved, ignored or used up): the money-in order stops with it, so an
        # ignored crisis never pays the card behind the player's back (review of spec 7.7).
        return state
    state = _pay_overdue(state)
    # The facts `credit` owns, fresh after the payment; the rest are the context's.
    facts = {
        **ctx.facts,
        "card_minimum_missed_months": card_minimum_missed_months(state),
        "net_debt_excl_family": net_debt_excl_family(state),
    }
    true = triggers.true_triggers(state, facts, ctx.config)
    if not true:
        return _with_run(state, run.model_copy(update={"ended": "solved"}))
    if len(run.steps) >= CRISIS_STEPS_MAX:
        return _with_run(state, run.model_copy(update={"ended": "used_up"}))
    return state
