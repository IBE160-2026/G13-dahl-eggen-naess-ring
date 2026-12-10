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

A preview (FR-47, EXPERIENCE «Offer card») is what next month would be like: the kroner
left after spending each month (the wage − round(share × wage) at the level next month
spends at, the fact `next_spending_level`, config's shares; `work` never reads `money`),
next month's free evenings (`wellbeing.evenings`), and a warning when next month's free
time is under config's `free_time_low`. Every figure is formatted here (AD-13).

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
from fractions import Fraction
from typing import cast

from pydantic import BaseModel

from app.features.work.engine.hours import (
    hourly_rate,
    month_hours,
    monthly_pay,
    paid_twelfths,
    weekly_limit,
    weekly_paid_hours,
)
from app.features.work.engine.income import wage_in
from app.features.work.engine.jobs import can_take, held_job, running_job, work_section
from app.features.work.engine.section import Job
from app.features.work.engine.tax import tax_in, year_taxes, year_wages
from app.shared.engine.content_model import (
    JOB_OPTIONS,
    ConfigVersion,
    JobOption,
    LibraryVersion,
    LifeGoal,
    SpendingLevel,
)
from app.shared.engine.context import ViewContext
from app.shared.engine.format import format_kroner, format_month, format_signed_kroner, render
from app.shared.engine.rounding import round_half_up
from app.shared.engine.state import LAST_MONTH, GameCore, section
from app.shared.engine.unlocks import is_open, next_opening, opens_at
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
LOCKED_ENDED = "Livet er ferdig, så du kan ikke ta eller si opp en jobb."
LOCKED_SETUP = "Du kan ta en jobb når oppstarten er ferdig."
LOCKED_LAST_MONTH = "Siste måned. Endringer her gjelder fra neste måned, så de får ingen virkning."
LOCKED_QUIT = "Du har allerede sagt opp."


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
    """A job the player can take now (FR-47, FR-48)."""

    option: JobOption
    # The FR-18 row's name, «Deltidsjobb».
    title: str
    workplace: str
    role: str
    # «10 t i uka · 136,41 kr i timen · 5 911 kr i måneden».
    terms: str
    # «Starter i april».
    starts_text: str
    # «Deltidsjobben slutter når denne starter.» for the full-time job over a part-time
    # one; else null.
    replaces_text: str | None
    preview: JobPreviewView
    # Why «Ta jobben» is locked; null when it can be sent.
    locked_reason: str | None


class JobPart(BaseModel):
    """The job view (surface 16)."""

    current: CurrentJobView | None
    offers: list[JobOfferView]
    # «Deltidsjobb kan du ta fra mars.» with no offer and a job opening later; else null.
    next_text: str | None
    # «Jobb 10 t i uka» while a job runs in the open month; else null.
    sticker: str | None


def _text(
    library: LibraryVersion, kind: str, key: str, params: dict[str, str] | None = None
) -> str:
    return render(library.text(kind, key).text, params or {})


def format_hours(hours: Decimal | Fraction) -> str:
    """Hours with at most one decimal and a decimal comma: «10», «37,5», «43,3»."""
    tenths = round_half_up(Fraction(hours) * 10)
    whole, part = divmod(tenths, 10)
    return f"{whole}" if part == 0 else f"{whole},{part}"


def format_rate(rate: Decimal) -> str:
    """An hourly rate with two decimals and a decimal comma: «136,41»."""
    return f"{rate:.2f}".replace(".", ",")


def _month(month: int, open_month: int, config: ConfigVersion) -> str:
    return format_month(month, open_month=open_month, start_year=config.figures.start_year.value)


def _evenings_text(count: int) -> str:
    return ONE_EVENING if count == 1 else MANY_EVENINGS.format(count=count)


def preview(
    weekly: Decimal, month: int, config: ConfigVersion, level: SpendingLevel
) -> JobPreviewView:
    """Next month (`month` + 1) with `weekly` hours a week (0: no job) at spending `level`."""
    nxt = month + 1
    paid = paid_twelfths(weekly, nxt, config)
    wage = monthly_pay(weekly, nxt, config) if weekly > 0 else 0
    share = config.figures.spending_shares.value[level]
    left = wage - round_half_up(share * wage)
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
    job: Job,
    month: int,
    library: LibraryVersion,
    config: ConfigVersion,
    level: SpendingLevel,
    turn: str | None,
) -> CurrentJobView:
    shown = month if job.runs_in(month) else job.start_month
    paid = paid_twelfths(job.weekly_hours, shown, config)
    hours = format_hours(month_hours(paid))
    hours_text = (
        MONTH_HOURS_NOW.format(hours=hours)
        if shown == month
        else MONTH_HOURS_IN.format(hours=hours, month=_month(shown, month, config))
    )
    pay = monthly_pay(job.weekly_hours, shown, config)
    return CurrentJobView(
        option=job.option,
        workplace=_text(library, WORK_TEXTS, f"workplace.{job.option}"),
        role=_text(library, WORK_TEXTS, f"role.{job.option}"),
        rate_text=RATE_TEXT.format(rate=format_rate(hourly_rate(shown, config))),
        weekly_text=WEEKLY_TEXT.format(hours=format_hours(job.weekly_hours)),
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
        quit_preview=preview(Decimal(0), month, config, level) if job.held else None,
        quit_locked_reason=turn if turn is not None else (None if job.held else LOCKED_QUIT),
    )


def _offer(
    option: JobOption,
    month: int,
    held: Job | None,
    library: LibraryVersion,
    config: ConfigVersion,
    level: SpendingLevel,
    turn: str | None,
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
        replaces_text=REPLACES_TEXT if held is not None else None,
        preview=preview(weekly, month, config, level),
        locked_reason=turn,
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
    offers = [
        _offer(option, month, held, library, config, level, turn)
        for option in takeable
        if is_open(config, option, month, goal)
    ]
    next_text = None
    if not offers:
        row = next_opening(config, month, goal, takeable)
        if row is not None:
            name = _text(library, TEASER_TEXTS, f"name.{row.option}")
            next_text = NEXT_TEXT.format(name=name, month=_month(opens_at(row), month, config))
    return JobPart(
        current=(
            _current(shown, month, library, config, level, turn) if shown is not None else None
        ),
        offers=offers,
        next_text=next_text,
        sticker=(
            STICKER_TEXT.format(hours=format_hours(running.weekly_hours))
            if running is not None
            else None
        ),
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
