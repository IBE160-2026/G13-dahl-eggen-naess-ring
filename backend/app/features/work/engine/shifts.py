"""One-off shifts (FR-47, FR-52, rules 1, 2, 3, 10 and 12, worked example 29, Story 6.7).
Pure; `Decimal` only.

The employer's one-off shifts are config's `one_off_shifts` (id, hours, the ages offered
at), named by the `work` texts `shift.<id>`. The month step `one_off_shifts` (slot
`income`, after the income step and 6.6's `employer_offers`) offers them: in a month a job
runs in, before month 60 (no income step follows it, so a shift then would never be
paid), it draws `min(one_off_shifts_per_month, eligible)` of the shifts offered at the
player's age in whole years that month, sorted by id, one draw key per slot
(`draws.one_off_shift_key`) so they are drawn without replacement, and stores them as
`ShiftOffer`s in `work.shift_offers`, in id order. The draw is the `work` slice's own
(AD-6: the unit that applies a drawn result draws it), stored the first time.

`place_shift{shift, slot?, plan_version}` is a plan action (`plan_action=True`): it places
one of this month's offered shifts on a free evening, like an activity, and moves no
money. It refuses `wrong_step` during the setup, then `invalid_option` (NFR-7) when the
shift isn't offered this month, is placed already, no job runs this month, it is month 60,
no evening is free (or `slot` isn't), or this month's hours with it would pass rule 10's
monthly cap (`fits`): the job's paid twelfths (its weekly hours with extra shifts × 52, at
most the cap) + a summer job's paid twelfths this month + 12 × the hours of the placed
shifts and this one ≤ 12 × the cap (52 h in grunnskole, 173 h after; worked example 29 c,
c2). The shift's pay is its hours × the hourly rate for the player's age in the month
worked, rounded once now (rule 2) and stored with it (`PlannedShift.pay`).

A placed shift takes its evening and nothing else: its hours never enter a wage record's
twelfths, so rule 12's free time and the month's evenings (fixed when the month opened)
leave them out (worked example 29 d), and it has no wellbeing effect. `remove_activity`
removes it like an activity; `repeat_plan` never repeats one. The next month's income step
pays the stored pays (`income.py`), also after a quit, since the job lasted to the end of
the month the shifts were worked in. No choice record is written for a shift yet (the
spine's AD-9 note): the pay's cause is the system cause `one_off_shift`.
"""

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel

from app.features.work.engine.hours import MONTHS_PER_YEAR, hourly_rate, monthly_cap
from app.features.work.engine.jobs import running_job, work_section
from app.features.work.engine.plan import (
    free_slots,
    month_evenings,
    placed_in,
    shifts_in,
    with_plan,
)
from app.features.work.engine.section import PlannedShift, ShiftOffer, WorkSection
from app.features.work.engine.summer import job_twelfths, summer_for
from app.shared.engine.actions import ActionModel
from app.shared.engine.content_model import ConfigVersion
from app.shared.engine.context import KernelContext
from app.shared.engine.draws import one_off_shift_key
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.rounding import round_half_up
from app.shared.engine.selection import age_in_months
from app.shared.engine.state import LAST_MONTH, GameCore, section, with_section


class ShiftDrawError(Exception):
    """A stored one-off shift draw that doesn't index the month's eligible shifts."""


class PlaceShiftAction(ActionModel):
    """Place this month's one-off shift `shift` on evening `slot` (1-based), or on the first
    free one without it."""

    type: Literal["place_shift"]
    shift: str
    slot: int | None = None
    plan_version: int


def offered_in(work: WorkSection, month: int) -> tuple[ShiftOffer, ...]:
    """The one-off shifts offered in `month`, in id order."""
    return tuple(offer for offer in work.shift_offers if offer.month == month)


def shift_pay(hours: Decimal, month: int, config: ConfigVersion) -> int:
    """A shift's pay: its hours × the rate for the player's age in `month`, the month it is
    worked, rounded once (rule 2). 6.5 h at 17 is 906 kr; 4 h at 15 is 546 kr."""
    return round_half_up(hours * hourly_rate(month, config))


def can_offer(work: WorkSection, month: int) -> bool:
    """Whether one-off shifts can be offered and placed in `month`: a job runs then (the
    month it was quit in too), and an income step follows (not month 60)."""
    return month < LAST_MONTH and running_job(work, month) is not None


def month_twelfths(work: WorkSection, month: int, config: ConfigVersion) -> Decimal:
    """`month`'s hours as they stand, in twelfths: the job's paid twelfths (extra shifts
    included, at most the cap), a summer job paid this month, and the placed shifts."""
    summer = summer_for(work, month)
    summer_twelfths = summer.paid_twelfths if summer is not None and summer.paid else None
    shifts = sum((placed.hours for placed in shifts_in(work, month)), Decimal(0))
    return (
        job_twelfths(work, month, config)
        + (summer_twelfths if summer_twelfths is not None else Decimal(0))
        + MONTHS_PER_YEAR * shifts
    )


def fits(work: WorkSection, month: int, hours: Decimal, config: ConfigVersion) -> bool:
    """Whether a shift of `hours` fits `month`'s monthly cap beside its hours as they stand
    (rule 10, exactly in twelfths)."""
    cap = MONTHS_PER_YEAR * monthly_cap(month, config)
    return month_twelfths(work, month, config) + MONTHS_PER_YEAR * hours <= cap


def apply_one_off_shifts[S: BaseModel](state: S, ctx: KernelContext, month: int) -> S:
    """The `one_off_shifts` month step: `month`'s offered shifts drawn and stored, once."""
    work = work_section(state)
    if not can_offer(work, month) or offered_in(work, month):
        return state
    age = age_in_months(month) // MONTHS_PER_YEAR
    figures = ctx.config.figures
    pool = sorted(
        (shift for shift in figures.one_off_shifts.value if shift.offered_at(age)),
        key=lambda shift: shift.id,
    )
    chosen = []
    for slot in range(min(figures.one_off_shifts_per_month.value, len(pool))):
        state, index = ctx.draws.draw(state, month, one_off_shift_key(slot), len(pool))
        if not 0 <= index < len(pool):
            raise ShiftDrawError(
                f"month {month}'s stored one-off shift draw {index} for slot {slot} is "
                f"outside 0..{len(pool) - 1}"
            )
        chosen.append(pool.pop(index))
    if not chosen:
        return state
    offers = tuple(
        ShiftOffer(month=month, shift=shift.id, hours=shift.hours)
        for shift in sorted(chosen, key=lambda shift: shift.id)
    )
    work = work_section(state)
    return with_section(
        state, work.model_copy(update={"shift_offers": (*work.shift_offers, *offers)})
    )


def apply_place_shift[S: BaseModel](state: S, action: PlaceShiftAction, ctx: KernelContext) -> S:
    if not ctx.facts["gift_done"]:
        raise ActionRefused("wrong_step")
    month = section(state, GameCore).current_month
    work = work_section(state)
    offer = next((o for o in offered_in(work, month) if o.shift == action.shift), None)
    if offer is None or not can_offer(work, month):
        raise ActionRefused("invalid_option")
    shifts = shifts_in(work, month)
    if any(placed.shift == offer.shift for placed in shifts):
        raise ActionRefused("invalid_option")
    free = free_slots((*placed_in(work, month), *shifts), month_evenings(state, month, ctx.config))
    if action.slot is None:
        if not free:
            raise ActionRefused("invalid_option")
        slot = free[0]
    elif action.slot in free:
        slot = action.slot
    else:
        raise ActionRefused("invalid_option")
    if not fits(work, month, offer.hours, ctx.config):
        raise ActionRefused("invalid_option")
    new = PlannedShift(
        slot=slot,
        shift=offer.shift,
        hours=offer.hours,
        pay=shift_pay(offer.hours, month, ctx.config),
    )
    return with_plan(state, month, placed_in(work, month), shifts=(*shifts, new))
