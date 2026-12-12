"""The view part `crisis` (AD-13, UX-DR26, UX-DR27, Stories 7.5 and 7.7). Pure.

- `check`: rule 8's band before continuing, from the kernel's one check on the after-the-plan
  copy (`crisis.build_check`, Story 7.5).
- `skipped`: the note in «Denne måneden» while the open month's due crisis was skipped at its
  opening recheck (Story 7.5).
- `step` (Story 7.7, null unless the fact `crisis_open`): the crisis step on Hjem. The event's
  title and text, the step's text (step n's, the last one past its length, with `{owed}`
  filled), the counter («Valg 1 av maks 3») and the step number, what is owed (`owed`, raw and
  formatted), the triggers true now (the `crisis` texts of rule 8's band), the card warning's
  figures when the warning is due this month (FR-31: the crisis shows them first; the warning
  then counts as shown, since the crisis took the month), and the options offered now
  (`crisis_month.step_options`), each with the event's text, when it lands («Skjer nå», or
  the month it starts), what it brings now (the moped's resale value, the BSU withdrawal),
  family's stored answer under «Spør mamma om hjelp» once asked, and the action that takes it.
  Story 7.8: «Del opp hele kortgjelden»'s note names the plan's monthly instalment and its
  months by month 60, what the player has left each month (`plan.left_each_month`, the
  loans' next instalments taken off, #468), when that is below the instalment that
  instalments are charged even when the money doesn't reach, and, for a plan whose term
  runs past month 60, that the rest becomes debt at 20.
- `ended` (Story 7.7): the open month's crisis once it ended, for the end screen. The ending's
  text as the heading (the event's `solved`, `ignored` or `used_up`), and a line per figure
  that moved since the crisis opened (the current account, the card's overdue amount, the
  card's balance, rule 8's net debt; each left out when it was 0 then and now), better, worse
  or the same, then a line per step taken (asking family followed by family's answer, FR-27;
  the payment plan followed by its instalment, its months by month 60 and the rest line,
  Story 7.8), and the button's text.

Every figure is formatted by AD-13's formatters; the texts are `crisis` library texts and the
event's own.
"""

from typing import Literal

from pydantic import BaseModel

from app.features.credit.engine import crisis_month
from app.features.credit.engine.card import card_balance, credit_section
from app.features.credit.engine.crisis import (
    CRISIS_TEXTS,
    CrisisCheckView,
    build_check,
    net_debt_excl_family,
)
from app.features.credit.engine.family import stored_answer
from app.features.credit.engine.loan import months_text
from app.features.credit.engine.plan import left_each_month, months_by_last, plan_payment
from app.features.credit.engine.section import CrisisRun
from app.features.credit.engine.view import (
    CardWarningInfoView,
    CardWarningRowView,
    answer_text,
    warning_info,
    warning_rows,
)
from app.features.credit.engine.warning import warning_bill
from app.shared.engine import triggers
from app.shared.engine.content_model import ConfigVersion, CrisisEvent, LibraryVersion
from app.shared.engine.context import ViewContext
from app.shared.engine.crisis_options import CrisisOptionId
from app.shared.engine.format import format_kroner, format_month, render
from app.shared.engine.ledger import LedgerSection
from app.shared.engine.selection import crisis_item
from app.shared.engine.state import GameCore, section

CrisisLineTone = Literal["better", "worse", "same"]


class CrisisActionView(BaseModel):
    """The action an option sends."""

    type: Literal["crisis_choice"]
    option: CrisisOptionId


class CrisisOptionView(BaseModel):
    """An option the crisis step offers now."""

    id: CrisisOptionId
    # The event's text for it («Selg mopeden»).
    label: str
    # When it lands: «Skjer nå», or «Fra mai».
    lands: str
    # What it brings now in kroner, raw and formatted; null when it brings nothing now.
    amount: int | None
    amount_text: str | None
    # Family's stored answer under «Spør mamma om hjelp» once asked, or the payment plan's
    # instalment, months and what is left each month (Story 7.8); null otherwise.
    note: str | None
    action: CrisisActionView


class CrisisWarningView(BaseModel):
    """The card warning's figures inside a crisis month (FR-31)."""

    heading: str
    rows: list[CardWarningRowView]
    info: CardWarningInfoView


class CrisisStepView(BaseModel):
    """The open crisis month's step (surface 21, UX-DR27)."""

    event_id: str
    title: str
    text: str
    # Step n's text with what is owed filled in.
    step_text: str
    # The step the player is on (1-3), and the most there are.
    step: int
    steps_max: int
    # «Valg 1 av maks 3».
    counter: str
    owed_label: str
    owed: int
    owed_text: str
    triggers_label: str
    # The texts of rule 8's triggers true now.
    triggers: list[str]
    # The card warning's figures when it is due this month; null otherwise.
    warning: CrisisWarningView | None
    options_label: str
    options: list[CrisisOptionView]
    # The dimmed mirror's text alternative and marker, as on the event screen.
    scene_alt: str
    marker: str


class CrisisLineView(BaseModel):
    """A line of the end screen: what changed, and whether it is better, worse or the same."""

    text: str
    tone: CrisisLineTone


class CrisisEndView(BaseModel):
    """The open month's crisis once it ended (UX-DR27)."""

    month: int
    outcome: Literal["solved", "ignored", "used_up"]
    title: str
    heading: str
    lines: list[CrisisLineView]
    button: str
    # The mirror's text alternative and marker, as on the step.
    scene_alt: str
    marker: str


class CrisisPart(BaseModel):
    """Rule 8's crisis check (Story 7.5), and the crisis month (Story 7.7)."""

    # Null with no active life past the setup.
    check: CrisisCheckView | None
    # Shown in Hjem's «Denne måneden» while the open month's crisis was skipped; else null.
    skipped: str | None
    # The crisis step while the crisis waits for its steps; null otherwise.
    step: CrisisStepView | None = None
    # The end screen once the open month's crisis ended; null otherwise.
    ended: CrisisEndView | None = None


def _text(library: LibraryVersion, key: str, params: dict[str, str] | None = None) -> str:
    return render(library.text(CRISIS_TEXTS, key).text, params or {})


_EVENT_TEXTS = "event"


def _scene_alt(library: LibraryVersion, vctx: ViewContext) -> str:
    return render(library.text(_EVENT_TEXTS, "scene_alt").text, {"nickname": vctx.nickname})


def _lands(library: LibraryVersion, config: ConfigVersion, lands: int, month: int) -> str:
    if lands <= month:
        return _text(library, "lands.now")
    start_year = config.figures.start_year.value
    name = format_month(lands, open_month=month, start_year=start_year)
    return _text(library, "lands.later", {"month": name})


def _plan_note(
    state: BaseModel,
    vctx: ViewContext,
    library: LibraryVersion,
    config: ConfigVersion,
    month: int,
) -> str:
    """«Del opp hele kortgjelden»'s note (Story 7.8): the instalment and the months it is
    charged by month 60, what is left each month, the line when that is below the
    instalment, and the line that the rest becomes debt at 20 when the term runs past 60."""
    payment = plan_payment(config, card_balance(state))
    term = config.figures.payment_plan_term.value
    charged = months_by_last(month, term)
    left = left_each_month(state, vctx.facts, config)
    parts = [
        _text(
            library,
            "plan.note",
            {"amount": format_kroner(payment), "months": months_text(charged)},
        ),
        _text(library, "plan.left", {"amount": format_kroner(left)}),
    ]
    if left < payment:
        parts.append(_text(library, "plan.short"))
    if charged < term:
        parts.append(_text(library, "plan.rest"))
    return " ".join(parts)


def _step(
    state: BaseModel,
    vctx: ViewContext,
    library: LibraryVersion,
    config: ConfigVersion,
    event: CrisisEvent,
    run: CrisisRun,
    month: int,
) -> CrisisStepView:
    step = min(len(run.steps) + 1, crisis_month.CRISIS_STEPS_MAX)
    owed = crisis_month.owed(state, vctx.facts, config)
    owed_text = format_kroner(owed)
    step_text = render(event.steps[min(step, len(event.steps)) - 1], {"owed": owed_text})
    true = triggers.true_triggers(state, vctx.facts, config)
    bill = warning_bill(state, month)
    warning = (
        CrisisWarningView(
            heading=_text(library, "step.warning"),
            rows=warning_rows(library, config, bill),
            info=warning_info(library),
        )
        if bill is not None
        else None
    )
    answer = stored_answer(state, month, event.id)
    options = []
    for option in crisis_month.step_options(state, vctx, event, month):
        label = event.engine_options.text(option.id) or ""
        note = answer_text(library, answer) if option.id == "ask_family" and answer else None
        if option.id == "payment_plan":
            note = _plan_note(state, vctx, library, config, month)
        options.append(
            CrisisOptionView(
                id=option.id,
                label=label,
                lands=_lands(library, config, option.lands_month, month),
                amount=option.amount,
                amount_text=format_kroner(option.amount) if option.amount is not None else None,
                note=note,
                action=CrisisActionView(type="crisis_choice", option=option.id),
            )
        )
    return CrisisStepView(
        event_id=event.id,
        title=event.title,
        text=event.text,
        step_text=step_text,
        step=step,
        steps_max=crisis_month.CRISIS_STEPS_MAX,
        counter=_text(
            library,
            "step.counter",
            {"step": str(step), "max": str(crisis_month.CRISIS_STEPS_MAX)},
        ),
        owed_label=_text(library, "step.owed"),
        owed=owed,
        owed_text=owed_text,
        triggers_label=_text(library, "step.triggers"),
        triggers=[_text(library, f"trigger.{trigger}") for trigger in true],
        warning=warning,
        options_label=_text(library, "step.options"),
        options=options,
        scene_alt=_scene_alt(library, vctx),
        marker=vctx.nickname,
    )


def _line(
    library: LibraryVersion, key: str, before: int, after: int, *, higher_is_better: bool
) -> CrisisLineView | None:
    if before == 0 and after == 0:
        return None
    if after == before:
        tone: CrisisLineTone = "same"
    elif (after > before) == higher_is_better:
        tone = "better"
    else:
        tone = "worse"
    text = _text(library, key, {"before": format_kroner(before), "after": format_kroner(after)})
    return CrisisLineView(text=text, tone=tone)


def _ended(
    state: BaseModel,
    vctx: ViewContext,
    library: LibraryVersion,
    event: CrisisEvent,
    run: CrisisRun,
) -> CrisisEndView:
    assert run.ended is not None
    book = section(state, LedgerSection)
    card = credit_section(state).card
    start = run.start
    figures = (
        ("end.current", start.current, book.current.amount, True),
        ("end.overdue", start.overdue, card.overdue if card is not None else 0, False),
        ("end.card", start.card, book.card.amount, False),
        ("end.net_debt", start.net_debt, net_debt_excl_family(state), False),
    )
    lines = [
        line
        for key, before, after, better in figures
        if (line := _line(library, key, before, after, higher_is_better=better)) is not None
    ]
    answer = stored_answer(state, run.month, event.id)
    plan = credit_section(state).plan
    for taken in run.steps:
        label = event.engine_options.text(taken.option) or taken.option
        lines.append(
            CrisisLineView(text=_text(library, "end.step", {"option": label}), tone="same")
        )
        if taken.option == "ask_family" and answer is not None:
            # Family's answer (FR-27), so a crisis that asking family ended still shows it.
            lines.append(CrisisLineView(text=answer_text(library, answer), tone="same"))
        if taken.option == "payment_plan" and plan is not None and plan.taken_month == run.month:
            # The plan taken (Story 7.8): its instalment and the months it is charged by
            # month 60, and that the rest becomes debt at 20 when the term runs past 60.
            charged = months_by_last(plan.taken_month, plan.term)
            params = {"amount": format_kroner(plan.payment), "months": months_text(charged)}
            lines.append(CrisisLineView(text=_text(library, "end.plan", params), tone="same"))
            if charged < plan.term:
                lines.append(CrisisLineView(text=_text(library, "plan.rest"), tone="same"))
    return CrisisEndView(
        month=run.month,
        outcome=run.ended,
        title=event.title,
        heading=getattr(event.endings, run.ended),
        lines=lines,
        button=_text(library, "end.button"),
        scene_alt=_scene_alt(library, vctx),
        marker=vctx.nickname,
    )


def build_crisis(vctx: ViewContext) -> CrisisPart | None:
    """The crisis check, the skipped note, the crisis step and its end screen; null with no
    playthrough or no active life."""
    state, library, config = vctx.state, vctx.content, vctx.config
    if state is None or library is None or config is None:
        return None
    core = section(state, GameCore)
    if core.status != "active":
        return None
    month = core.current_month
    check = vctx.crisis_check
    skipped = triggers.skipped_in(state, month)
    stored = crisis_item(state, month)
    step = ended = None
    if stored is not None:
        event = crisis_month.crisis_event(library, stored)
        run = crisis_month.run_for(state, month)
        if run is not None and vctx.pending == "crisis_step":
            step = _step(state, vctx, library, config, event, run, month)
        done = crisis_month.ended_run(state)
        if done is not None:
            ended = _ended(state, vctx, library, event, done)
    return CrisisPart(
        check=build_check(state, library, config, check, month) if check is not None else None,
        skipped=_text(library, "skipped") if skipped else None,
        step=step,
        ended=ended,
    )
