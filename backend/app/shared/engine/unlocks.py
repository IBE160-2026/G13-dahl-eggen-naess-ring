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
(NFR-7: «hasn't unlocked yet»); Story 6.3's `take_job` is its first caller.
"""

from collections.abc import Iterable

from app.shared.engine.content_model import ConfigVersion, LifeGoal, UnlockOption, UnlockRow
from app.shared.engine.refusals import ActionRefused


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


def is_open(config: ConfigVersion, option: UnlockOption, month: int, goal: LifeGoal | None) -> bool:
    """Whether `option` can be taken in `month` by a player with `goal`: its row is for
    that goal, has opened and hasn't closed. An option with no row is never open."""
    for row in unlock_rows(config, goal):
        if row.option == option:
            return opens_at(row) <= month and (row.closes is None or month <= row.closes)
    return False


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
