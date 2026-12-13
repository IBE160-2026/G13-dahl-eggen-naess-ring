"""The `work` slice's section of the state (AD-21, Story 6.3; the summer jobs, Story 6.4;
the month plans, Story 6.1; what each month's plan applied and dropped, Story 6.2; the
hours requests, the employer's offers, the hours changes and the extra shifts, Story 6.6;
the one-off shifts offered and placed, Story 6.7). Pure."""

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.shared.engine.content_model import JobOption


class HoursChange(BaseModel):
    """A change of a job's weekly hours (FR-47, Story 6.6): the hours offer the player said
    yes to sets `weekly_hours` from `from_month` (the month after the answer)."""

    model_config = ConfigDict(frozen=True)

    from_month: int
    weekly_hours: Decimal


class Job(BaseModel):
    """A job the player took (FR-47): its FR-18 option, its weekly hours (config's, a
    quoted decimal), the first month it runs (the month after it was taken) and its last
    (the month it was quit or replaced in; None while it is held), the choice record
    taking it made (`choice:<seq>`, FR-48), and for the full-time job that replaced a
    running part-time job, that job's `choice_seq` (`replaces`), so quitting the new job
    before it starts gives the old one back."""

    model_config = ConfigDict(frozen=True)

    option: JobOption
    weekly_hours: Decimal
    start_month: int
    end_month: int | None = None
    choice_seq: int
    replaces: int | None = None
    # Story 6.6: the hours offers said yes to, oldest first.
    hours_changes: tuple[HoursChange, ...] = ()

    @property
    def held(self) -> bool:
        """Taken and not quit (nor replaced)."""
        return self.end_month is None

    def runs_in(self, month: int) -> bool:
        """Whether the job runs, and is paid, in `month`."""
        return self.start_month <= month and (self.end_month is None or month <= self.end_month)

    def setting_in(self, month: int) -> Decimal:
        """The job's weekly hours setting in `month` (Story 6.6): its last hours change
        from `month` or earlier, else the hours it was taken with. Extra shifts come on top
        (`hours.weekly_in`)."""
        changes = [change for change in self.hours_changes if change.from_month <= month]
        return changes[-1].weekly_hours if changes else self.weekly_hours


class SummerJob(BaseModel):
    """A summer job the player took (FR-47, FR-48, Story 6.4): the July it is paid in (the
    month after its offer month), its hours (config's `summer_job_hours`) and the choice
    record taking it made. July's income step sets what it paid for: the hours it got in
    twelfths of an hour (the hours cut to the monthly cap the job's hours leave, not
    rounded; 0 when it was cancelled) and its pay in whole kroner. Both are None until
    then."""

    model_config = ConfigDict(frozen=True)

    month: int
    hours: Decimal
    choice_seq: int
    paid_twelfths: Decimal | None = None
    amount: int | None = None

    @property
    def paid(self) -> bool:
        """Its July's income step has run (it was paid, cut or cancelled)."""
        return self.paid_twelfths is not None


class WageRecord(BaseModel):
    """What the income step paid when `month` opened (rule 10): the wage in whole kroner,
    and the hours it paid for in twelfths of an hour (weekly hours × 52, at most 12 × the
    monthly cap), exact, which rule 12's weekly work hours read. In a July with a summer
    job (Story 6.4) both are the two jobs' sums, so every reader of wages sees both."""

    model_config = ConfigDict(frozen=True)

    month: int
    amount: int
    paid_twelfths: Decimal = Decimal(0)


class TaxRecord(BaseModel):
    """What the tax step charged when `month` opened (rule 3, Story 6.5): the increase in
    the year's tax, in whole kroner, above 0 (a month with none has no record)."""

    model_config = ConfigDict(frozen=True)

    month: int
    amount: int


class PlannedActivity(BaseModel):
    """An activity placed on a free evening (FR-52, FR-53, Story 6.1): the evening (1-based,
    «Kveld n»), the activity's id and version, and its price in whole kroner when it was
    placed (0 for a free one). Story 7.2: whether it is card-payable, stored with the price,
    so the plan's check and continue pay it the same way; a plan from before it pays from
    the accounts."""

    model_config = ConfigDict(frozen=True)

    slot: int
    activity: str
    version: int
    cost: int
    card_payable: bool = False


NotPlacedReason = Literal["no_evening", "not_available", "missing"]


class NotPlaced(BaseModel):
    """One of last month's activities «Samme kvelder som i <måned>» couldn't place (Story
    6.1, #123): no free evening was left, it isn't available now (age, flags, gone from
    the library), or it can't be paid, with the kroner missing (0 for the other reasons)."""

    model_config = ConfigDict(frozen=True)

    activity: str
    reason: NotPlacedReason
    missing: int = 0


class AppliedActivity(BaseModel):
    """A planned activity the `planned_activities` step applied when its month ended (Story
    6.2): the evening, the activity's id and version, what it cost in whole kroner (0 for a
    free one) and the choice record it made (`choice:<seq>`, FR-36). `card_declined`
    (#411): it was card-payable while card use was on, didn't fit under the card's room,
    and the accounts paid it (FR-26: «the card was declined»)."""

    model_config = ConfigDict(frozen=True)

    slot: int
    activity: str
    version: int
    cost: int
    choice_seq: int
    card_declined: bool = False


DroppedReason = Literal["not_available", "missing"]


class DroppedActivity(BaseModel):
    """A planned activity the `planned_activities` step dropped when its month ended (Story
    6.2, worked example 25 b, «Ble ikke noe av»): it was no longer available (age, flags,
    an invitation's month, gone from the library), or the current account and savings
    couldn't pay it, with the kroner missing (0 for the other reason). It cost nothing and
    changed nothing."""

    model_config = ConfigDict(frozen=True)

    slot: int
    activity: str
    version: int
    reason: DroppedReason
    missing: int = 0


class PlannedShift(BaseModel):
    """A one-off shift placed on a free evening (FR-47, Story 6.7): the evening (1-based),
    the shift's id, its hours, and its pay in whole kroner, rounded once when it was placed
    at the rate for the player's age in the month worked. The income step of the month
    after pays exactly that."""

    model_config = ConfigDict(frozen=True)

    slot: int
    shift: str
    hours: Decimal
    pay: int


class MonthPlan(BaseModel):
    """The plan of `month` (Story 6.1): its placed activities in evening order, and what the
    last «Samme kvelder som i <måned>» couldn't place, cleared by the next place or remove.
    A month with nothing planned has no plan. When the month ends (Story 6.2) the
    `planned_activities` step stores what it applied and what it dropped, in evening order;
    both are empty until then."""

    model_config = ConfigDict(frozen=True)

    month: int
    placed: tuple[PlannedActivity, ...] = ()
    not_placed: tuple[NotPlaced, ...] = ()
    applied: tuple[AppliedActivity, ...] = ()
    dropped: tuple[DroppedActivity, ...] = ()
    # Story 6.7: the one-off shifts placed, in evening order. They share the evenings with
    # the activities and are paid the month after; continue doesn't apply them.
    shifts: tuple[PlannedShift, ...] = ()


class MonthInvitations(BaseModel):
    """The invitations of a lived month (#299, FR-50's CM-4 count): how many invitation
    messages arrived in `month`, and how many of them had their activity applied when the
    month ended. Stored by the `planned_activities` step for a month with at least one
    invitation; only the facts `invitations_received` and `invitations_applied` read it."""

    model_config = ConfigDict(frozen=True)

    month: int
    received: int
    applied: int


HoursDirection = Literal["more", "fewer"]
WorkOfferKind = Literal["hours", "extra_shifts"]
# An hours offer's outcome: an offer, or a no because the hours are at the limit or floor.
WorkOfferOutcome = Literal["offer", "at_limit", "at_floor"]
WorkOfferAnswer = Literal["yes", "no"]


class HoursRequest(BaseModel):
    """The player asked for more or fewer hours in `month` (FR-47, Story 6.6); the employer
    answers next month. A quit or a replacement in `month` cancels it: no answer comes."""

    model_config = ConfigDict(frozen=True)

    month: int
    direction: HoursDirection
    cancelled: bool = False


class WorkOffer(BaseModel):
    """An offer from the employer that arrived in `month` (FR-47, FR-55, Story 6.6).

    `hours`: the answer to last month's request, applying from `month` + 1: the weekly
    hours it sets (`weekly_hours`) and the hours it really adds or removes (`extra_hours`),
    or a no (`outcome` `at_limit`/`at_floor`, with the hours as they stand and 0).
    `extra_shifts`: the drawn extra shifts, `extra_hours` a week for `months` months from
    `month` + 1, `weekly_hours` being the weekly hours with them.

    It is open only in `month`, unanswered and not lapsed; the answer is stored, a no too
    (FR-56). A quit or a replacement lapses it at once."""

    model_config = ConfigDict(frozen=True)

    month: int
    kind: WorkOfferKind
    direction: HoursDirection | None = None
    weekly_hours: Decimal
    extra_hours: Decimal
    months: int | None = None
    outcome: WorkOfferOutcome = "offer"
    answer: WorkOfferAnswer | None = None
    lapsed: bool = False


class ExtraShifts(BaseModel):
    """Extra shifts the player took (FR-47, Story 6.6): `hours` a week on top of the job's
    setting from `start_month` through `end_month`, from the offer (or the event) of
    `offered_month`. Ended from the job view, or by a quit or a replacement, they stop after
    that month (`end_month` set to it, `ended`)."""

    model_config = ConfigDict(frozen=True)

    start_month: int
    end_month: int
    hours: Decimal
    offered_month: int
    ended: bool = False

    def runs_in(self, month: int) -> bool:
        return self.start_month <= month <= self.end_month


class ShiftOffer(BaseModel):
    """A one-off shift the employer offers in `month` (FR-47, Story 6.7): the shift's id and
    its hours, as drawn when the month opened (`shifts.apply_one_off_shifts`)."""

    model_config = ConfigDict(frozen=True)

    month: int
    shift: str
    hours: Decimal


class WoundDown(BaseModel):
    """The hours requests, offers and extra shifts as they stood before the job taken with
    `choice_seq` replaced the one held and wound them down (Story 6.6). Quitting that job
    before it starts is an undo: the replaced job is held again and these come back."""

    model_config = ConfigDict(frozen=True)

    choice_seq: int
    requests: tuple[HoursRequest, ...] = ()
    offers: tuple[WorkOffer, ...] = ()
    extra_shifts: tuple[ExtraShifts, ...] = ()


class WorkSection(BaseModel):
    """The jobs taken, oldest first, every wage paid and every tax charged, oldest first,
    the summer jobs taken (Story 6.4), oldest first, and the month plans (Story 6.1), oldest
    first. Story 6.6 adds the hours requests, the employer's offers and the extra shifts
    taken, each oldest first; Story 6.7 the one-off shifts offered each month, oldest
    first. #299 adds the invitation counts of each lived month with invitations, oldest
    first. Every field has a default, so a document from before Story 6.3 (or 6.5, 6.4,
    6.1, 6.6, 6.7, #299) loads with no upgrade step (AD-21)."""

    model_config = ConfigDict(frozen=True)

    jobs: tuple[Job, ...] = ()
    wages: tuple[WageRecord, ...] = ()
    taxes: tuple[TaxRecord, ...] = ()
    summer_jobs: tuple[SummerJob, ...] = ()
    plans: tuple[MonthPlan, ...] = ()
    requests: tuple[HoursRequest, ...] = ()
    offers: tuple[WorkOffer, ...] = ()
    extra_shifts: tuple[ExtraShifts, ...] = ()
    shift_offers: tuple[ShiftOffer, ...] = ()
    wound_down: WoundDown | None = None
    invitations: tuple[MonthInvitations, ...] = ()
