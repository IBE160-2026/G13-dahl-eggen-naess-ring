"""The FR-18 age unlock table (Story 4.1). Pure.

The table is config (`unlock_table` in `content/config/vN/figures.yaml`): each row names
an option, the game month it opens (rule 11), the age it opens at, the figure that holds
its price and, for the big experience, the life goal it belongs to. The teaser (FR-15)
reads it here; `/aaret` (Story 4.2) and the options' opening (Story 5.3) read the same
table, so an age or a price is written once.
"""

from app.shared.engine.content_model import ConfigVersion, LifeGoal, UnlockRow


def unlock_rows(config: ConfigVersion, goal: LifeGoal | None) -> list[UnlockRow]:
    """The table's rows that apply to a player with `goal`, in table order: a row for
    another life goal is left out."""
    return [row for row in config.figures.unlock_table.value if row.goal in (None, goal)]


def next_unlock(config: ConfigVersion, month: int, goal: LifeGoal | None) -> UnlockRow | None:
    """The first row whose month is after `month`, or None when nothing is left to unlock.
    The table is in order of month, so on a tie the row listed first wins."""
    return next((row for row in unlock_rows(config, goal) if row.month > month), None)
