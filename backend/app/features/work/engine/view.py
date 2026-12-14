"""The `work` slice's view (AD-13, UX-DR19, Story 6.3): the `job` part and the wage chip.
Pure.

`job` is the job view (surface 16, `/jobb`), null with no playthrough:

- `current`: the job held, or, with none held, the job that runs in the open month (one
  quit this month). Its workplace and role (`work` texts), the hourly rate («136,41 kr i
  timen»), weekly hours («10 t i uka»), the month's hours («43,3 t denne måneden»), the
  weekly limit and the expected pay, all for the month shown: the open month while the job
  runs, else the month it starts. `starts_text` while it hasn't started, `ends_text` once it
  is quit. «Si opp jobben» has its preview and the reason it is locked: the turn lock (a
  life that is over, the setup steps, month 60, where a change that lands next month has
  no effect, FR-49) or a job already quit.
- `offers`: each job option open for the player now (`unlocks.is_open`) that they can take
  beside the job held (none held, or the full-time job over a part-time one), in FR-18
  order, with its title (the teaser's name), workplace, role, terms, when it starts, what it
  replaces, its preview and its turn lock.
- `next_text`: with no offer, when the next job the player could take opens; else null.
- `sticker`: «Jobb 10 t i uka» while a job runs in the open month, for the scene.
- `summer` (Story 6.4): the summer job taken, from the take through its July.

Story 6.4's summer offer joins `offers` in an offer month of its row (`offered_now`) while
no summer job is taken for the July after: its terms («120 t i juli · 139,40 kr i timen ·
16 728 kr»), `cut_text` (`summer.cut`) when July's job hours as they stand cut it, a July
preview (the summer pay left after spending, July's evenings with both jobs' hours), and
`locked_reason` `summer.cap_full` when they leave 0 h, else the turn lock. The summer card
names it with the hours it gets and its status: «Starter i juli» (or, before July, `summer.cut`
or `summer.cap_full` when July's job hours as they stand cut it), then «Betalt i juli.», or
in a July that cut or cancelled it, `summer.cut` or `summer.cancelled`, which is also that
July's line `work.summer` in «Hva gikk pengene til?».

A preview (FR-47, EXPERIENCE «Offer card») is what next month would be like: the kroner
left after spending each month (the wage − round(share × wage) at the level next month
spends at, the fact `next_spending_level`, config's shares; `work` never reads `money`),
next month's free evenings (`wellbeing.evenings`), and a warning when next month's free
time is under config's `free_time_low`. Every figure is formatted here (AD-13). In June
with a summer job taken for July, the quit and offer previews count it too: its pay and
hours, cut to the room the job's hours under the change leave, as July's income step
cuts them (review after merge, 2026-12-10).

Story 6.6 adds the hours and the employer's offers (FR-47, FR-56, UX-DR19, UX-DR40):

- the job card's «Faste timer» is the setting in the month shown, and its month's hours,
  pay and the sticker are the weekly hours there (`hours.weekly_in`: the setting plus the
  extra shifts running);
- `hours` for the job held: «Du har spurt om flere timer. Sjefen svarer i <måned>.» while
  this month's request waits, else the lock on «Spør om flere/færre timer»: «Svar på
  tilbudet først.» while an hours offer is open, the turn lock, or month 59's (an answer in
  month 60 applies from 61);
- `extra_shifts`: the extra shifts running now or later (or ended this month), «4 t ekstra
  i uka fra oktober», «Slutter etter <måned>», whether they were ended, next month without
  them, and the lock on ending them;
- `employer_offers`: every offer, newest first, with its message's phone row, title,
  terms, a preview of next month with a yes and the warning when a yes would cut the
  summer job taken (only while it is open), its status (`open`, `accepted`, `declined`,
  `expired`, or `refused` for a no at the limit or floor) and its status line;
- `dot`: an offer is open and not locked, for the Jobb tab (UX-DR40).

Every preview's «igjen etter forbruk» is next month's wage less the tax rule 3 would charge
on it in its year (the year's tax on the wages so far and it, less the tax charged so far;
6.5's deferred item), then less spending's share of what's left. The words are the job
view's own, like 6.3's.

Story 6.7 adds `shifts`: this month's one-off shifts (FR-47, FR-56, UX-DR19) under «Vakter
du kan ta i november», each with its name, «4 t · +546 kr lønn i desember» (the plan's
words, `plan_view.shift_meta`) and whether it is placed («I planen»); null with none this
month. They are placed in /plan.

The `hub_month` row is the wage chip, «+8 452 kr lønn», in a month the income step paid a
wage.

Story 6.5 adds two rows for tax (rule 3). The `hub_summary` row `work.tax` is «Skatt» in
«Hva gikk pengene til?», with the month's tax and the meta line, in a month the tax step
charged tax. The `year_end.money` row `work.tax` is the year's tax line, before the BSU
line: `tax.year` with the year's tax and wages when the wages are above trygdeavgift's
lower limit, `tax.none` with the wages and the limit when they are above 0 and at or under
it, else `tax.no_wage`. Its live figures are placeholders filled by `format_kroner`, as the
BSU's year-end line's are (AD-13's dated exception).
"""

from decimal import Decimal
from typing import Literal, cast

from pydantic import BaseModel

from app.features.work.engine.hours import (
    format_hours,
    hourly_rate,
    month_hours,
    monthly_cap,
    monthly_pay,
    paid_twelfths,
    weekly_in,
    weekly_limit,
    weekly_paid_hours,
)
from app.features.work.engine.income import shift_pay_for, wage_in
from app.features.work.engine.jobs import can_take, held_job, running_job, work_section
from app.features.work.engine.offers import (
    accepted,
    can_end,
    employer_answer,
    ended_shifts,
    is_open,
    months_text,
    pending_request,
    room_terms,
)
from app.features.work.engine.plan import shifts_in
from app.features.work.engine.plan_view import shift_locks, shift_meta, shift_name
from app.features.work.engine.section import (
    ExtraShifts,
    Job,
    SummerJob,
    WorkOffer,
    WorkOfferKind,
    WorkSection,
)
from app.features.work.engine.shifts import offered_in, shift_pay
from app.features.work.engine.summer import (
    full_twelfths,
    job_twelfths,
    room_beside,
    room_twelfths,
    summer_for,
    summer_pay,
    summer_twelfths,
)
from app.features.work.engine.tax import tax_in, year_tax, year_taxes, year_wages
from app.shared.engine.content_model import (
    JOB_OPTIONS,
    SUMMER_JOB,
    ConfigVersion,
    EmployerArrival,
    JobOption,
    LibraryVersion,
    LifeGoal,
    SpendingLevel,
    WorkOption,
)
from app.shared.engine.context import ViewContext
from app.shared.engine.format import format_kroner, format_month, format_signed_kroner, render
from app.shared.engine.ledger import year_of
from app.shared.engine.rounding import round_half_up
from app.shared.engine.selection import MessagesSection
from app.shared.engine.state import LAST_MONTH, GameCore, section
from app.shared.engine.unlocks import is_open as option_open
from app.shared.engine.unlocks import next_opening, offered_now, opens_at
from app.shared.engine.view import HubChipView, MonthSummaryRow, YearMoneyRow
from app.shared.engine.wellbeing import evenings, free_time, school_hours

WORK_TEXTS = "work"
TEASER_TEXTS = "teaser"
# The job view's own words beside the engine's figures (UX-DR19, mockup V.jobb).
RATE_TEXT = "{rate} kr i timen"
HOURS_TEXT = "{hours} t"
WEEKLY_TEXT = "{hours} t i uka"
MONTH_HOURS_NOW = "{hours} t denne måneden"
MONTH_HOURS_IN = "{hours} t i {month}"
PAY_LABEL = "Lønn i {month}"
STARTS_TEXT = "Starter i {month}"
ENDS_TEXT = "Du har sagt opp. Siste måned i jobben er {month}."
REPLACES_TEXT = "Deltidsjobben slutter når denne starter."
TERMS_TEXT = "{weekly} · {rate} · {pay} i måneden"
NEXT_TEXT = "{name} kan du ta fra {month}."
STICKER_TEXT = "Jobb {hours} t i uka"
LEFT_TEXT = "{amount} igjen etter forbruk hver måned"
EVENINGS_TEXT = "{count} i {month}"
ONE_EVENING = "1 fri kveld"
MANY_EVENINGS = "{count} frie kvelder"
LOW_FREE_TIME = (
    "Fritiden blir {free} i {month}. Under {low} gir det mer stress og mindre sosialt liv."
)
# Why an action can't be sent now (the bank's turn lock, EXPERIENCE «No amount possible»;
# FR-49 in month 60).
LOCKED_ENDED = "Spillet er avsluttet, så du kan ikke ta eller si opp en jobb."
LOCKED_SETUP = "Du kan ta en jobb når oppstarten er ferdig."
LOCKED_LAST_MONTH = "Siste måned. Endringer her gjelder fra neste måned, så de får ingen virkning."
LOCKED_QUIT = "Du har allerede sagt opp."
# The summer job (Story 6.4): its terms and the summer card's status once paid in full.
SUMMER_TERMS_TEXT = "{hours} · {rate} · {pay}"
PAID_TEXT = "Betalt i {month}."
# Hours requests, the employer's offers and extra shifts (Story 6.6).
DIRECTION_WORDS = {"more": "flere", "fewer": "færre"}
PENDING_TEXT = "Du har spurt om {direction} timer. Sjefen svarer i {month}."
LOCKED_ANSWER_FIRST = "Svar på tilbudet først."
LOCKED_NO_ANSWER_TIME = (
    "Sjefen svarer i siste måned, og nye timer gjelder fra måneden etter, så de får ingen virkning."
)
EXTRA_TEXT = "{hours} ekstra i uka fra {start}"
EXTRA_STATUS = "Slutter etter {month}"
LOCKED_EXTRA_LAST = "Ekstravaktene slutter etter denne måneden uansett."
OFFER_TITLES = {"more": "Flere timer", "fewer": "Færre timer", "extra_shifts": "Ekstravakter"}
HOURS_OFFER_TERMS = "{weekly} fra {start} · {change}"
CHANGE_MORE = "{hours} mer"
CHANGE_FEWER = "{hours} mindre"
EXTRA_OFFER_TERMS = "{hours} ekstra i uka i {months} fra {start} · {weekly}"
AT_LIMIT_TEXT = "Sjefen sa nei: du jobber allerede så mye du kan, {limit}."
AT_FLOOR_TEXT = "Sjefen sa nei: færre enn {floor} i uka går ikke."
OFFER_OPEN_TEXT = "Tilbudet gjelder bare i {month}."
OFFER_ACCEPTED_TEXT = "Du sa ja takk."
OFFER_DECLINED_TEXT = "Du sa nei takk."
OFFER_EXPIRED_TEXT = "Tilbudet gjaldt bare i {month}."
# An open extra-shift offer with no room left under rule 10 for a yes (#408 review).
NO_ROOM_TEXT = "Ekstravaktene får ikke plass ved siden av timene du har fra neste måned."
# Story 6.7: one-off shifts.
SHIFTS_HEADING = "Vakter du kan ta i {month}"
# T-460 (reserved on #294): an offer that lapsed when the job was quit or replaced.
OFFER_LAPSED_TEXT = "Tilbudet falt bort da du sluttet i jobben."


class JobPreviewView(BaseModel):
    """What next month is like with a change (FR-47): kroner left after spending each
    month, next month's free evenings, and a warning when its free time is low."""

    # Raw kroner, for comparisons only; the UI shows `left_text`.
    left: int
    # «2 113 kr igjen etter forbruk hver måned».
    left_text: str
    # Next month's free evenings, raw and as «4 frie kvelder i april».
    evenings: int
    evenings_text: str
    # «Fritiden blir 25 i april. Under 50 …»; null when next month's free time is 50 or more.
    warning: str | None


class CurrentJobView(BaseModel):
    """The job held, or the one ending this month (UX-DR19)."""

    option: JobOption
    workplace: str
    role: str
    # «136,41 kr i timen».
    rate_text: str
    # «10 t i uka».
    weekly_text: str
    # «43,3 t denne måneden», or «43,3 t i april» before the job starts.
    month_hours_text: str
    # The weekly limit, «12 t i uka».
    limit_text: str
    # «Lønn i april» and the expected pay, raw and «5 911 kr».
    pay_label: str
    pay: int
    pay_text: str
    # «Starter i april» while the job hasn't started; else null.
    starts_text: str | None
    # «Du har sagt opp. Siste måned i jobben er mars.» once quit; else null.
    ends_text: str | None
    # «Si opp jobben»'s preview; null once quit.
    quit_preview: JobPreviewView | None
    # Why «Si opp jobben» is locked; null when it can be sent.
    quit_locked_reason: str | None


class JobOfferView(BaseModel):
    """A job the player can take now (FR-47, FR-48), or the summer job (Story 6.4)."""

    option: WorkOption
    # The FR-18 row's name, «Deltidsjobb».
    title: str
    workplace: str
    role: str
    # «10 t i uka · 136,41 kr i timen · 5 911 kr i måneden»; the summer job's «120 t i juli
    # · 139,40 kr i timen · 16 728 kr».
    terms: str
    # The summer job's hours cut by July's job hours as they stand now, «Sommerjobben får
    # bare 43 t, …» (Story 6.4); else null.
    cut_text: str | None
    # «Starter i april».
    starts_text: str
    # «Deltidsjobben slutter når denne starter.» for the full-time job over a part-time
    # one; else null.
    replaces_text: str | None
    preview: JobPreviewView
    # Why «Ta jobben» is locked; null when it can be sent. The summer job's reads that
    # July's job hours fill the monthly cap (Story 6.4).
    locked_reason: str | None


class SummerJobView(BaseModel):
    """The summer job taken (Story 6.4), from the take through its July."""

    # Its July (game month), raw: the thread asks whether it answers its offer.
    month: int
    # The FR-18 row's name, «Sommerjobb».
    title: str
    workplace: str
    role: str
    # «120 t i juli · 139,40 kr i timen · 16 728 kr» with the hours it gets (or got).
    terms: str
    # «Starter i juli», then «Betalt i juli.», or the cut or the cancel note.
    status_text: str


class HoursView(BaseModel):
    """Asking for more or fewer hours (FR-47, Story 6.6), for the job held."""

    # «Du har spurt om flere timer. Sjefen svarer i mai.» while this month's request waits
    # for its answer; the buttons don't show then. Else null.
    pending_text: str | None
    # Why «Spør om flere/færre timer» are locked: «Svar på tilbudet først.» while an hours
    # offer is open, the turn lock, or month 59's (the answer would come too late to
    # matter); null when they can be sent.
    locked_reason: str | None


class ExtraShiftsView(BaseModel):
    """The extra shifts taken (Story 6.6), from the take through their last month."""

    # «4 t ekstra i uka fra oktober».
    text: str
    # «Slutter etter desember», or after the month they were ended in.
    status_text: str
    # Ended from the job view (or by a quit): the button reads «Avsluttet», locked.
    ended: bool
    # Next month without them; null once ended.
    end_preview: JobPreviewView | None
    # Why «Avslutt ekstravaktene» is locked: the turn lock, or they end after this month
    # anyway; null when it can be sent (or once ended).
    locked_reason: str | None


WorkOfferStatus = Literal["open", "accepted", "declined", "expired", "refused"]


class WorkOfferView(BaseModel):
    """An offer from the employer (Story 6.6): an answer to an hours request or extra
    shifts, the same card in /jobb and in its message's thread."""

    kind: WorkOfferKind
    # The month it arrived in (game month).
    month: int
    # The phone row of its message, `m<month>-<index>`; null when none arrived.
    message_key: str | None
    # «Flere timer», «Færre timer», «Ekstravakter».
    title: str
    # «12 t i uka fra mars · 2 t mer»; «4 t ekstra i uka i 3 måneder fra oktober · 14 t i
    # uka»; a no's hours as they stand, «40 t i uka».
    terms: str
    # Next month with a yes; null unless it is open.
    preview: JobPreviewView | None
    # A yes would cut the summer job taken («Sommerjobben får bare 43 t, …»); else null.
    summer_warning: str | None
    status: WorkOfferStatus
    # «Tilbudet gjelder bare i mars.», «Du sa ja takk.», «Du sa nei takk.», «Tilbudet
    # gjaldt bare i mars.», or a no's reason.
    status_text: str
    # Why «Ja takk»/«Nei takk» are locked (the turn lock); null when they can be sent.
    locked_reason: str | None


class JobShiftView(BaseModel):
    """One of this month's one-off shifts in the job view (Story 6.7)."""

    id: str
    # The shift's name, «Varetelling».
    title: str
    # «6,5 t · +906 kr lønn i januar».
    meta: str
    # Placed in this month's plan: the row shows «I planen» instead of «Til planen».
    placed: bool
    # Why the plan can't take it, in the plan's own words: the turn lock or «For mange
    # timer: …» (F6, #529). «Til planen» is locked with it. Null when it can be placed, and
    # when only the free evenings are full, since the plan is where one is freed. The row
    # shows «I planen» when `placed`, whatever this says.
    locked_reason: str | None


class JobShiftsView(BaseModel):
    """This month's one-off shifts (FR-47, FR-56, Story 6.7)."""

    # «Vakter du kan ta i november».
    heading: str
    items: list[JobShiftView]


class JobPart(BaseModel):
    """The job view (surface 16)."""

    current: CurrentJobView | None
    offers: list[JobOfferView]
    # «Deltidsjobb kan du ta fra mars.» with no offer and a job opening later; else null.
    next_text: str | None
    # «Jobb 10 t i uka» while a job runs in the open month; else null.
    sticker: str | None
    # The summer job taken, from the take through its July (Story 6.4); else null.
    summer: SummerJobView | None
    # Story 6.6: asking for hours, for the job held; else null.
    hours: HoursView | None
    # The extra shifts running now or from next month, or ended this month; else null.
    extra_shifts: ExtraShiftsView | None
    # Every offer from the employer, newest first.
    employer_offers: list[WorkOfferView]
    # An offer is open: the Jobb tab's dot (UX-DR40).
    dot: bool
    # Story 6.7: this month's one-off shifts; null with none.
    shifts: JobShiftsView | None = None


def _text(
    library: LibraryVersion, kind: str, key: str, params: dict[str, str] | None = None
) -> str:
    return render(library.text(kind, key).text, params or {})


def format_rate(rate: Decimal) -> str:
    """An hourly rate with two decimals and a decimal comma: «136,41»."""
    return f"{rate:.2f}".replace(".", ",")


def _month(month: int, open_month: int, config: ConfigVersion) -> str:
    return format_month(month, open_month=open_month, start_year=config.figures.start_year.value)


def _evenings_text(count: int) -> str:
    return ONE_EVENING if count == 1 else MANY_EVENINGS.format(count=count)


def preview(
    weekly: Decimal,
    month: int,
    config: ConfigVersion,
    level: SpendingLevel,
    state: BaseModel,
    summer: SummerJob | None = None,
) -> JobPreviewView:
    """Next month (`month` + 1) with `weekly` hours a week (0: no job) at spending `level`.
    With `summer`, the summer job taken for that July, its pay and hours count too, cut to
    the room `weekly` leaves under the cap as July's income step cuts them (Story 6.4).
    The tax counts the year's wages and tax so far in `state` (Story 6.6)."""
    nxt = month + 1
    paid = paid_twelfths(weekly, nxt, config)
    wage = monthly_pay(weekly, nxt, config) if weekly > 0 else 0
    if summer is not None:
        got = summer_twelfths(summer.hours, room_beside(paid, nxt, config))
        wage += summer_pay(got, nxt, config)
        paid += got
    return _preview(wage, paid, month, config, level, state)


def preview_tax(
    wage: int, month: int, config: ConfigVersion, state: BaseModel, alongside: int = 0
) -> int:
    """The tax rule 3 would charge on `wage` paid next month (Story 6.6, 6.5's deferred
    preview tax), beside `alongside`, other wage paid that month: next month's tax with
    both less its tax with `alongside` alone. A month's tax is the year's tax on that
    year's wages so far plus the month's, less the tax charged so far, never below 0; a
    new year starts from 0."""
    nxt = month + 1
    same_year = year_of(nxt) == year_of(month)
    so_far = year_wages(state, month) if same_year else 0
    charged = year_taxes(state, month) if same_year else 0

    def due(amount: int) -> int:
        return max(year_tax(so_far + amount, nxt, config) - charged, 0)

    return due(alongside + wage) - due(alongside)


def _preview(
    wage: int,
    paid: Decimal,
    month: int,
    config: ConfigVersion,
    level: SpendingLevel,
    state: BaseModel,
    alongside: int = 0,
) -> JobPreviewView:
    """Next month with the kroner left of `wage` after its tax (beside `alongside`, other
    wage paid next month) and spending's share of what's left, and its free time with
    `paid` twelfths of work. The one-off shifts placed this month are paid next month
    whatever the player does with the job (Story 6.7, #408 review), so their pay is added
    to `wage`; their hours stay out of the free time (rule 12)."""
    nxt = month + 1
    share = config.figures.spending_shares.value[level]
    wage += shift_pay_for(work_section(state), month)
    net = wage - preview_tax(wage, month, config, state, alongside)
    left = net - round_half_up(share * net)
    free = free_time(school_hours(nxt), weekly_paid_hours(paid))
    count = evenings(free, config)
    name = _month(nxt, month, config)
    low = config.figures.wellbeing_changes.value.free_time_low
    warning = LOW_FREE_TIME.format(free=free, month=name, low=low) if free < low else None
    return JobPreviewView(
        left=left,
        left_text=LEFT_TEXT.format(amount=format_kroner(left)),
        evenings=count,
        evenings_text=EVENINGS_TEXT.format(count=_evenings_text(count), month=name),
        warning=warning,
    )


def _turn_lock(state: BaseModel, vctx: ViewContext) -> str | None:
    """Why neither action can be sent: a life that is over, the setup, or month 60."""
    core = section(state, GameCore)
    if core.status != "active":
        return LOCKED_ENDED
    if not vctx.facts["gift_done"]:
        return LOCKED_SETUP
    if core.current_month >= LAST_MONTH:
        return LOCKED_LAST_MONTH
    return None


def _current(
    state: BaseModel,
    job: Job,
    month: int,
    library: LibraryVersion,
    config: ConfigVersion,
    level: SpendingLevel,
    turn: str | None,
    summer: SummerJob | None,
) -> CurrentJobView:
    shown = month if job.runs_in(month) else job.start_month
    # Story 6.6: the month's hours and pay with the extra shifts; «Faste timer» the setting.
    weekly = weekly_in(work_section(state), job, shown, config)
    paid = paid_twelfths(weekly, shown, config)
    hours = format_hours(month_hours(paid))
    hours_text = (
        MONTH_HOURS_NOW.format(hours=hours)
        if shown == month
        else MONTH_HOURS_IN.format(hours=hours, month=_month(shown, month, config))
    )
    pay = monthly_pay(weekly, shown, config)
    return CurrentJobView(
        option=job.option,
        workplace=_text(library, WORK_TEXTS, f"workplace.{job.option}"),
        role=_text(library, WORK_TEXTS, f"role.{job.option}"),
        rate_text=RATE_TEXT.format(rate=format_rate(hourly_rate(shown, config))),
        weekly_text=WEEKLY_TEXT.format(hours=format_hours(job.setting_in(shown))),
        month_hours_text=hours_text,
        limit_text=WEEKLY_TEXT.format(hours=weekly_limit(shown, config)),
        pay_label=PAY_LABEL.format(month=_month(shown, month, config)),
        pay=pay,
        pay_text=format_kroner(pay),
        starts_text=(
            STARTS_TEXT.format(month=_month(job.start_month, month, config))
            if job.start_month > month
            else None
        ),
        ends_text=(
            ENDS_TEXT.format(month=_month(job.end_month, month, config))
            if job.end_month is not None
            else None
        ),
        quit_preview=(
            preview(Decimal(0), month, config, level, state, summer) if job.held else None
        ),
        quit_locked_reason=turn if turn is not None else (None if job.held else LOCKED_QUIT),
    )


def _offer(
    state: BaseModel,
    option: JobOption,
    month: int,
    held: Job | None,
    library: LibraryVersion,
    config: ConfigVersion,
    level: SpendingLevel,
    turn: str | None,
    summer: SummerJob | None,
) -> JobOfferView:
    weekly = config.figures.job_weekly_hours.value[option]
    start = month + 1
    pay = monthly_pay(weekly, start, config)
    terms = TERMS_TEXT.format(
        weekly=WEEKLY_TEXT.format(hours=format_hours(weekly)),
        rate=RATE_TEXT.format(rate=format_rate(hourly_rate(start, config))),
        pay=format_kroner(pay),
    )
    return JobOfferView(
        option=option,
        title=_text(library, TEASER_TEXTS, f"name.{option}"),
        workplace=_text(library, WORK_TEXTS, f"workplace.{option}"),
        role=_text(library, WORK_TEXTS, f"role.{option}"),
        terms=terms,
        starts_text=STARTS_TEXT.format(month=_month(start, month, config)),
        cut_text=None,
        replaces_text=REPLACES_TEXT if held is not None else None,
        preview=preview(weekly, month, config, level, state, summer),
        locked_reason=turn,
    )


def _hours(twelfths: Decimal) -> str:
    """Twelfths as the month's hours, «43 t»."""
    return HOURS_TEXT.format(hours=format_hours(month_hours(twelfths)))


def _cap_text(month: int, config: ConfigVersion) -> str:
    """The monthly cap in `month`, «173 t»."""
    return HOURS_TEXT.format(hours=monthly_cap(month, config))


def _summer_terms(twelfths: Decimal, pay: int, july: int, month: int, config: ConfigVersion) -> str:
    return SUMMER_TERMS_TEXT.format(
        hours=MONTH_HOURS_IN.format(
            hours=format_hours(month_hours(twelfths)), month=_month(july, month, config)
        ),
        rate=RATE_TEXT.format(rate=format_rate(hourly_rate(july, config))),
        pay=format_kroner(pay),
    )


def _cut_text(got: Decimal, july: int, library: LibraryVersion, config: ConfigVersion) -> str:
    return _text(
        library,
        WORK_TEXTS,
        "summer.cut",
        {"hours": _hours(got), "limit": _cap_text(july, config)},
    )


def _job_pay(work: WorkSection, month: int, config: ConfigVersion) -> int:
    """What the job running in `month` pays then, as it stands (extra shifts included);
    0 with none."""
    job = next((job for job in work.jobs if job.runs_in(month)), None)
    if job is None:
        return 0
    return monthly_pay(weekly_in(work, job, month, config), month, config)


def _summer_offer(
    state: BaseModel,
    work: WorkSection,
    month: int,
    library: LibraryVersion,
    config: ConfigVersion,
    level: SpendingLevel,
    turn: str | None,
) -> JobOfferView:
    """The summer job offered for the July after `month`, checked against July's job
    hours as they stand now."""
    july = month + 1
    hours = config.figures.summer_job_hours.value
    full = full_twelfths(hours)
    got = summer_twelfths(hours, room_twelfths(work, july, config))
    pay = summer_pay(got, july, config)
    if got <= 0:
        cap_full = {"limit": _cap_text(july, config)}
        locked = _text(library, WORK_TEXTS, "summer.cap_full", cap_full)
    else:
        locked = turn
    return JobOfferView(
        option=SUMMER_JOB,
        title=_text(library, TEASER_TEXTS, f"name.{SUMMER_JOB}"),
        workplace=_text(library, WORK_TEXTS, f"workplace.{SUMMER_JOB}"),
        role=_text(library, WORK_TEXTS, f"role.{SUMMER_JOB}"),
        terms=_summer_terms(full, summer_pay(full, july, config), july, month, config),
        cut_text=_cut_text(got, july, library, config) if 0 < got < full else None,
        starts_text=STARTS_TEXT.format(month=_month(july, month, config)),
        replaces_text=None,
        preview=_preview(
            pay,
            job_twelfths(work, july, config) + got,
            month,
            config,
            level,
            state,
            alongside=_job_pay(work, july, config),
        ),
        locked_reason=locked,
    )


def _summer_note(summer: SummerJob, library: LibraryVersion, config: ConfigVersion) -> str | None:
    """July's note for a summer job its income step cut or cancelled; else None."""
    got = summer.paid_twelfths
    if got is None or got >= full_twelfths(summer.hours):
        return None
    if got <= 0:
        limit = {"limit": _cap_text(summer.month, config)}
        return _text(library, WORK_TEXTS, "summer.cancelled", limit)
    return _cut_text(got, summer.month, library, config)


def _summer(
    work: WorkSection, month: int, library: LibraryVersion, config: ConfigVersion
) -> SummerJobView | None:
    """The summer job taken for next month, or the one paid this month."""
    summer = summer_for(work, month + 1) or summer_for(work, month)
    if summer is None:
        return None
    july = summer.month
    if summer.paid_twelfths is not None:
        got, pay = summer.paid_twelfths, summer.amount or 0
        note = _summer_note(summer, library, config)
        status = note if note is not None else PAID_TEXT.format(month=_month(july, month, config))
    else:
        got = summer_twelfths(summer.hours, room_twelfths(work, july, config))
        pay = summer_pay(got, july, config)
        # Before July, the hours it would get as they stand, with why when they're cut.
        if got <= 0:
            cap_full = {"limit": _cap_text(july, config)}
            status = _text(library, WORK_TEXTS, "summer.cap_full", cap_full)
        elif got < full_twelfths(summer.hours):
            status = _cut_text(got, july, library, config)
        else:
            status = STARTS_TEXT.format(month=_month(july, month, config))
    return SummerJobView(
        month=july,
        title=_text(library, TEASER_TEXTS, f"name.{SUMMER_JOB}"),
        workplace=_text(library, WORK_TEXTS, f"workplace.{SUMMER_JOB}"),
        role=_text(library, WORK_TEXTS, f"role.{SUMMER_JOB}"),
        terms=_summer_terms(got, pay, july, month, config),
        status_text=status,
    )


def _work_preview(
    state: BaseModel, work: WorkSection, month: int, config: ConfigVersion, level: SpendingLevel
) -> JobPreviewView:
    """Next month as `work` would make it (Story 6.6): the job running then with its weekly
    hours (setting and extra shifts), and the summer job taken for it, cut as its income
    step cuts it."""
    nxt = month + 1
    weekly = weekly_in(work, running_job(work, nxt), nxt, config)
    summer = summer_for(work, nxt)
    if summer is not None and summer.paid:
        summer = None
    return preview(weekly, month, config, level, state, summer)


def _hours_view(
    work: WorkSection, month: int, config: ConfigVersion, turn: str | None
) -> HoursView | None:
    """Asking for hours, for the job held; None with none held."""
    if held_job(work) is None:
        return None
    request = pending_request(work, month)
    if request is not None:
        pending = PENDING_TEXT.format(
            direction=DIRECTION_WORDS[request.direction], month=_month(month + 1, month, config)
        )
        return HoursView(pending_text=pending, locked_reason=None)
    if any(offer.kind == "hours" and is_open(offer, month) for offer in work.offers):
        locked = LOCKED_ANSWER_FIRST
    elif turn is not None:
        locked = turn
    elif month + 1 >= LAST_MONTH:
        locked = LOCKED_NO_ANSWER_TIME
    else:
        locked = None
    return HoursView(pending_text=None, locked_reason=locked)


def _shown_shifts(work: WorkSection, month: int) -> ExtraShifts | None:
    """The extra shifts running now or later, or ended this month: the latest."""
    shown = [shifts for shifts in work.extra_shifts if shifts.end_month >= month]
    return shown[-1] if shown else None


def _extra_shifts_view(
    state: BaseModel,
    work: WorkSection,
    month: int,
    config: ConfigVersion,
    level: SpendingLevel,
    turn: str | None,
) -> ExtraShiftsView | None:
    shifts = _shown_shifts(work, month)
    if shifts is None:
        return None
    text = EXTRA_TEXT.format(
        hours=HOURS_TEXT.format(hours=format_hours(shifts.hours)),
        start=_month(shifts.start_month, month, config),
    )
    status = EXTRA_STATUS.format(month=_month(shifts.end_month, month, config))
    if shifts.ended:
        return ExtraShiftsView(
            text=text, status_text=status, ended=True, end_preview=None, locked_reason=None
        )
    if turn is not None:
        locked: str | None = turn
    elif not can_end(work, month):
        locked = LOCKED_EXTRA_LAST
    else:
        locked = None
    return ExtraShiftsView(
        text=text,
        status_text=status,
        ended=False,
        end_preview=_work_preview(state, ended_shifts(work, month), month, config, level),
        locked_reason=locked,
    )


def _message_key(state: BaseModel, library: LibraryVersion, offer: WorkOffer) -> str | None:
    """The phone row of `offer`'s message: the employer message for it that arrived in its
    month (`m<month>-<index>`, as the phone keys its rows); None when none arrived."""
    answer = employer_answer(offer)
    for index, arrived in enumerate(section(state, MessagesSection).arrived):
        if arrived.month != offer.month:
            continue
        message = library.messages.get(arrived.id)
        if (
            message is not None
            and isinstance(message.arrival, EmployerArrival)
            and message.arrival.answer == answer
        ):
            return f"m{arrived.month}-{index}"
    return None


def _summer_warning(
    work: WorkSection,
    after: WorkSection,
    month: int,
    library: LibraryVersion,
    config: ConfigVersion,
) -> str | None:
    """The warning when a yes would cut the summer job taken (FR-47): its July's room with
    the yes (`after`) leaves it fewer hours than it gets now, and fewer than in full."""
    summer = next(
        (s for s in work.summer_jobs if not s.paid and s.month > month),
        None,
    )
    if summer is None:
        return None
    july = summer.month
    full = full_twelfths(summer.hours)
    got = summer_twelfths(summer.hours, room_twelfths(after, july, config))
    now = summer_twelfths(summer.hours, room_twelfths(work, july, config))
    if got >= full or got >= now:
        return None
    if got <= 0:
        return _text(library, WORK_TEXTS, "summer.cap_full", {"limit": _cap_text(july, config)})
    return _cut_text(got, july, library, config)


def _offer_terms(offer: WorkOffer, month: int, config: ConfigVersion) -> str:
    weekly = WEEKLY_TEXT.format(hours=format_hours(offer.weekly_hours))
    start = _month(offer.month + 1, month, config)
    hours = HOURS_TEXT.format(hours=format_hours(offer.extra_hours))
    if offer.kind == "extra_shifts":
        return EXTRA_OFFER_TERMS.format(
            hours=hours, months=months_text(offer.months or 0), start=start, weekly=weekly
        )
    if offer.outcome != "offer":
        return weekly
    change = (CHANGE_MORE if offer.direction == "more" else CHANGE_FEWER).format(hours=hours)
    return HOURS_OFFER_TERMS.format(weekly=weekly, start=start, change=change)


def _offer_status(
    offer: WorkOffer, month: int, config: ConfigVersion
) -> tuple[WorkOfferStatus, str]:
    name = _month(offer.month, month, config)
    if offer.outcome == "at_limit":
        limit = WEEKLY_TEXT.format(hours=format_hours(offer.weekly_hours))
        return "refused", AT_LIMIT_TEXT.format(limit=limit)
    if offer.outcome == "at_floor":
        floor = HOURS_TEXT.format(hours=format_hours(config.figures.hours_floor.value))
        return "refused", AT_FLOOR_TEXT.format(floor=floor)
    if offer.answer == "yes":
        return "accepted", OFFER_ACCEPTED_TEXT
    if offer.answer == "no":
        return "declined", OFFER_DECLINED_TEXT
    if is_open(offer, month):
        return "open", OFFER_OPEN_TEXT.format(month=name)
    if offer.lapsed:
        return "expired", OFFER_LAPSED_TEXT
    return "expired", OFFER_EXPIRED_TEXT.format(month=name)


def _work_offer(
    state: BaseModel,
    work: WorkSection,
    offer: WorkOffer,
    month: int,
    library: LibraryVersion,
    config: ConfigVersion,
    level: SpendingLevel,
    turn: str | None,
) -> WorkOfferView:
    status, status_text = _offer_status(offer, month, config)
    opened = status == "open"
    no_room = None
    if opened and offer.kind == "extra_shifts":
        # An open card shows the hours a yes gives now (rule 10's room after an hours yes).
        # With no room left a yes is refused (`invalid_option`), so both buttons are locked
        # with why, the card has no preview and it gives the Jobb tab no dot (#408 review).
        fitted = room_terms(work, offer, month, config)
        if fitted is None:
            no_room = NO_ROOM_TEXT
        else:
            offer = fitted
    previewed = opened and no_room is None
    after = accepted(work, offer, month, config) if previewed else work
    title_key = "extra_shifts" if offer.kind == "extra_shifts" else (offer.direction or "more")
    return WorkOfferView(
        kind=offer.kind,
        month=offer.month,
        message_key=_message_key(state, library, offer),
        title=OFFER_TITLES[title_key],
        terms=_offer_terms(offer, month, config),
        preview=_work_preview(state, after, month, config, level) if previewed else None,
        summer_warning=(
            _summer_warning(work, after, month, library, config) if previewed else None
        ),
        status=status,
        status_text=status_text,
        locked_reason=(turn or no_room) if opened else None,
    )


def _shifts_view(
    work: WorkSection,
    month: int,
    library: LibraryVersion,
    config: ConfigVersion,
    locks: dict[str, str | None],
) -> JobShiftsView | None:
    offers = offered_in(work, month)
    if not offers:
        return None
    placed = {p.shift: p for p in shifts_in(work, month)}
    items = []
    for offer in offers:
        planned = placed.get(offer.shift)
        pay = planned.pay if planned is not None else shift_pay(offer.hours, month, config)
        items.append(
            JobShiftView(
                id=offer.shift,
                title=shift_name(library, offer.shift),
                meta=shift_meta(offer.hours, pay, month, month, config),
                placed=planned is not None,
                locked_reason=locks[offer.shift],
            )
        )
    return JobShiftsView(
        heading=SHIFTS_HEADING.format(month=_month(month, month, config)), items=items
    )


def _level(vctx: ViewContext) -> SpendingLevel:
    level = vctx.facts.get("next_spending_level")
    return cast(SpendingLevel, level) if level in ("low", "normal", "high") else "normal"


def build_job(vctx: ViewContext) -> JobPart | None:
    """Null with no playthrough."""
    state, library, config = vctx.state, vctx.content, vctx.config
    if state is None or library is None or config is None:
        return None
    month = section(state, GameCore).current_month
    goal = cast("LifeGoal | None", vctx.facts.get("life_goal"))
    work = work_section(state)
    held = held_job(work)
    running = running_job(work, month)
    level = _level(vctx)
    turn = _turn_lock(state, vctx)
    shown = held if held is not None else running
    takeable = [option for option in JOB_OPTIONS if can_take(work, option)]
    # The summer job taken for next month's July counts in the jobs' previews (Story 6.4).
    pending = summer_for(work, month + 1)
    offers = [
        _offer(state, option, month, held, library, config, level, turn, pending)
        for option in takeable
        if option_open(config, option, month, goal)
    ]
    # The next job is told only when no job is offered; the summer offer doesn't hide it.
    next_text = None
    if not offers:
        row = next_opening(config, month, goal, takeable)
        if row is not None:
            name = _text(library, TEASER_TEXTS, f"name.{row.option}")
            next_text = NEXT_TEXT.format(name=name, month=_month(opens_at(row), month, config))
    if offered_now(config, SUMMER_JOB, month, goal) and pending is None:
        offers.append(_summer_offer(state, work, month, library, config, level, turn))
    employer_offers = [
        _work_offer(state, work, offer, month, library, config, level, turn)
        for offer in reversed(work.offers)
        if offer.month <= month
    ]
    return JobPart(
        current=(
            _current(state, shown, month, library, config, level, turn, pending)
            if shown is not None
            else None
        ),
        offers=offers,
        next_text=next_text,
        sticker=(
            STICKER_TEXT.format(hours=format_hours(weekly_in(work, running, month, config)))
            if running is not None
            else None
        ),
        summer=_summer(work, month, library, config),
        hours=_hours_view(work, month, config, turn),
        extra_shifts=_extra_shifts_view(state, work, month, config, level, turn),
        employer_offers=employer_offers,
        dot=turn is None
        and any(
            offer.status == "open" and offer.locked_reason is None for offer in employer_offers
        ),
        shifts=_shifts_view(work, month, library, config, shift_locks(state, vctx, config)),
    )


def build_wage_chip(vctx: ViewContext) -> HubChipView | None:
    """«+8 452 kr lønn» in a month the income step paid a wage; else None."""
    state, library = vctx.state, vctx.content
    if state is None or library is None:
        return None
    record = wage_in(state, section(state, GameCore).current_month)
    if record is None or record.amount <= 0:
        return None
    word = _text(library, WORK_TEXTS, "chip.wage")
    return HubChipView(
        kind="wage",
        amount=record.amount,
        text=f"{format_signed_kroner(record.amount)} {word}",
        sheet=None,
    )


# The rows' ids (Story 6.5): the month summary's tax row and the year end's tax line.
TAX_ROW_ID = "work.tax"
# Story 6.4: July's line when the summer job was cut or cancelled.
SUMMER_ROW_ID = "work.summer"


def build_summer_row(vctx: ViewContext) -> MonthSummaryRow | None:
    """In a July whose summer job was cut or cancelled, a line in «Hva gikk pengene til?»
    with the note; else None."""
    state, library, config = vctx.state, vctx.content, vctx.config
    if state is None or library is None or config is None:
        return None
    summer = summer_for(work_section(state), section(state, GameCore).current_month)
    note = _summer_note(summer, library, config) if summer is not None else None
    if note is None:
        return None
    return MonthSummaryRow(
        id=SUMMER_ROW_ID, title=note, amount=None, amount_text=None, meta=None, key="out"
    )


def build_tax_row(vctx: ViewContext) -> MonthSummaryRow | None:
    """«Skatt» in «Hva gikk pengene til?» with the month's tax, in a month the tax step
    charged tax; else None."""
    state, library = vctx.state, vctx.content
    if state is None or library is None:
        return None
    record = tax_in(state, section(state, GameCore).current_month)
    if record is None or record.amount <= 0:
        return None
    return MonthSummaryRow(
        id=TAX_ROW_ID,
        title=_text(library, WORK_TEXTS, "summary.tax"),
        amount=-record.amount,
        amount_text=format_kroner(-record.amount),
        meta=_text(library, WORK_TEXTS, "summary.tax_meta"),
        key="out",
    )


def build_tax_year_row(vctx: ViewContext) -> YearMoneyRow | None:
    """The year end's tax line: the year's tax and wages, or why there is none."""
    state, library, config = vctx.state, vctx.content, vctx.config
    if state is None or library is None or config is None:
        return None
    month = section(state, GameCore).current_month
    wages = year_wages(state, month)
    limit = config.figures.trygdeavgift_lower_limit.value
    if wages > limit:
        text = _text(
            library,
            WORK_TEXTS,
            "tax.year",
            {
                "amount": format_kroner(year_taxes(state, month)),
                "wage": format_kroner(wages),
            },
        )
    elif wages > 0:
        text = _text(
            library,
            WORK_TEXTS,
            "tax.none",
            {"wage": format_kroner(wages), "limit": format_kroner(limit)},
        )
    else:
        text = _text(library, WORK_TEXTS, "tax.no_wage")
    return YearMoneyRow(id=TAX_ROW_ID, text=text)
