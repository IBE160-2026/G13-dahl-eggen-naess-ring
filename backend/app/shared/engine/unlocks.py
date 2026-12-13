"""The FR-18 age unlock table (Stories 4.1 and 5.3). Pure.

The table is config (`unlock_table` in `content/config/vN/figures.yaml`): each row names
an option, the game month it opens (rule 11), the age it opens at, the figure that holds
its price, for the big experience the life goal it belongs to, and (Story 5.3) the months
its offer message arrives and the last month it can be taken. The teaser (FR-15),
`/aaret` (Story 4.2) and the options' opening (Story 5.3) read it here, so an age, a
month or a price is written once. Only this module reads the table's months.

An option is open from `opens_at(row)`, the earlier of its month and its first offer
month (the full-time job is offered in 54 and starts in 55, so its offer can be taken in
54), to its `closes`, and only for its row's life goal. Only the month counts: «only age
unlocks» (FR-18). `require_open` refuses an option that isn't open with `invalid_option`
(NFR-7: «hasn't unlocked yet»). Story 5.4's open options ask `row_for` (the row of an
option for a goal), `has_opened`, `has_closed` (past its last month) and `last_month` (for
the expired status's text), so no caller reads the months. Story 6.3's `take_job` calls
`require_open`, and the job view asks `next_opening` when the next job opens. Story 6.4's
summer job can be taken only in an offer month of its row (`offered_now`: 18, 30, 42), so
the July it is paid in is the month after, and the offer is gone after that July.
`OFFER_MONTH_ONLY` names it, and `lapsed_offer` gives the offer month that lapsed, so the
open options read it as expired outside an offer month (#378) without reading the months.
"""

from collections.abc import Iterable

from app.shared.engine.content_model import (
    SUMMER_JOB,
    ConfigVersion,
    LifeGoal,
    UnlockOption,
    UnlockRow,
)
from app.shared.engine.refusals import ActionRefused

# The options taken only in one of their row's offer months (Story 6.4: the summer job,
# `offered_now`); between those months the offer has lapsed.
OFFER_MONTH_ONLY: frozenset[UnlockOption] = frozenset({SUMMER_JOB})


def unlock_rows(config: ConfigVersion, goal: LifeGoal | None) -> list[UnlockRow]:
    """The table's rows that apply to a player with `goal`, in table order: a row for
    another life goal is left out."""
    return [row for row in config.figures.unlock_table.value if row.goal in (None, goal)]


def opens_at(row: UnlockRow) -> int:
    """The first month the row's option is open: its month, or its first offer month when
    that comes earlier."""
    return min(row.month, *row.offers) if row.offers else row.month


def next_unlock(config: ConfigVersion, month: int, goal: LifeGoal | None) -> UnlockRow | None:
    """The row that opens first after `month`, or None when nothing is left to unlock.
    On a tie the row listed first wins."""
    later = [row for row in unlock_rows(config, goal) if opens_at(row) > month]
    return min(later, key=opens_at, default=None)


def next_opening(
    config: ConfigVersion, month: int, goal: LifeGoal | None, options: Iterable[UnlockOption]
) -> UnlockRow | None:
    """The row among `options` that opens first after `month`, or None (Story 6.3: the
    job view's «when the next job opens»). On a tie the row listed first wins."""
    wanted = set(options)
    later = [
        row for row in unlock_rows(config, goal) if row.option in wanted and opens_at(row) > month
    ]
    return min(later, key=opens_at, default=None)


def row_for(config: ConfigVersion, option: UnlockOption, goal: LifeGoal | None) -> UnlockRow | None:
    """The row of `option` for a player with `goal`, or None when the table has none for
    that goal (the experience for goal 1 or 2)."""
    return next((row for row in unlock_rows(config, goal) if row.option == option), None)


def has_opened(row: UnlockRow, month: int) -> bool:
    """Whether the row's option has opened by `month`."""
    return opens_at(row) <= month


def has_been_offered(row: UnlockRow, month: int) -> bool:
    """Whether the row's first offer message is due by `month` (#497: the loan's notes wait
    for M-130 in month 49, though the loan opens in 37); a row with no offer months asks
    `has_opened` instead."""
    return min(row.offers) <= month if row.offers else has_opened(row, month)


def has_closed(row: UnlockRow, month: int) -> bool:
    """Whether `month` is after the row's last month (the experience after 56); a row with
    no `closes` never closes."""
    return row.closes is not None and month > row.closes


def last_month(row: UnlockRow) -> int | None:
    """The last month the row's option can be taken, for its expired status; None when it
    never closes."""
    return row.closes


def lapsed_offer(row: UnlockRow, month: int) -> int | None:
    """The latest offer month before `month` when the row's option is taken only in an
    offer month (`OFFER_MONTH_ONLY`) and `month` isn't one, for its expired status; None
    otherwise (also before its first offer month)."""
    if row.option not in OFFER_MONTH_ONLY or month in row.offers:
        return None
    return max((offer for offer in row.offers if offer < month), default=None)


def is_open(config: ConfigVersion, option: UnlockOption, month: int, goal: LifeGoal | None) -> bool:
    """Whether `option` can be taken in `month` by a player with `goal`: its row is for
    that goal, has opened and hasn't closed. An option with no row is never open."""
    row = row_for(config, option, goal)
    return row is not None and has_opened(row, month) and not has_closed(row, month)


def offered_now(
    config: ConfigVersion, option: UnlockOption, month: int, goal: LifeGoal | None
) -> bool:
    """Whether `option` is open in `month` and `month` is one of its row's offer months
    (Story 6.4: the summer job is taken in its offer month and paid the month after)."""
    row = row_for(config, option, goal)
    return row is not None and is_open(config, option, month, goal) and month in row.offers


def require_open(
    config: ConfigVersion, option: UnlockOption, month: int, goal: LifeGoal | None
) -> None:
    """Refuse an option that isn't open (`invalid_option`, 422) before anything changes."""
    if not is_open(config, option, month, goal):
        raise ActionRefused("invalid_option")


def offered_options(rows: Iterable[UnlockRow]) -> set[UnlockOption]:
    """The options among `rows` whose row has offer months, so the content check can ask
    without reading the months itself."""
    return {row.option for row in rows if row.offers}


def offers_due(config: ConfigVersion, month: int, goal: LifeGoal | None) -> list[UnlockRow]:
    """The rows for `goal` whose offer message is due in `month`, in table order."""
    return [row for row in unlock_rows(config, goal) if month in row.offers]
