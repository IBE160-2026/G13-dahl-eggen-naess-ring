"""The open month's results (AD-13). Pure.

A result is engine state, never rendered text: ids, integers and cause links that
`view()` renders from the pinned content. The kernel section `results` holds the open
month's entries; `ledger.open_month` resets it. An action's envelope names the entry it
appended by `result_id` (`"<month>-<n>"`).

One entry shape serves every choice (Story 2.5): the choice's ids and sequence number,
the balances around it, and one line per thing it did, each with its cause key, so the
cause-link check and Epic 9's «Hvorfor?» read the same data. A line's kind names what
it is (`saved`, `spent`, `received`, `monthly_cost`, `flag_set`, `flag_clear`, and later
stories' kinds); `effect` is the option effect's index, for the line's text in content.
"""

from collections.abc import Iterable

from pydantic import BaseModel, ConfigDict

from app.shared.engine.state import section, with_section


class ResultLine(BaseModel):
    """One thing a choice did."""

    model_config = ConfigDict(frozen=True)

    kind: str
    # Signed whole kroner, 0 for a line with no amount (a flag change).
    amount: int
    # The cause key of what it did (`choice:<seq>`), never rendered text (AD-9).
    cause: str
    # The index in the option's effects it came from; None for the pengegave's shares.
    effect: int | None = None


class ResultEntry(BaseModel):
    """What one choice did: the option, its lines and the balances around it."""

    model_config = ConfigDict(frozen=True)

    id: str
    # The choice's sequence number (AD-9), the cause of every line below.
    choice: int
    event_id: str
    option: int
    current_before: int
    current_after: int
    savings_before: int
    savings_after: int
    lines: list[ResultLine] = []
    # The playthrough's flags (`event_flags_set`: the content flags and the derived flags
    # that are set) just before the choice applied, sorted, so the room can compare the
    # state before a result with the state after it (Story 8.6). None when not recorded:
    # an entry stored before schema 3, or one whose writer records none (`credit`'s family
    # help).
    flags_before: list[str] | None = None


class ResultsSection(BaseModel):
    """The kernel section `results`: the open month and its entries, in order."""

    model_config = ConfigDict(frozen=True)

    month: int = 0
    entries: list[ResultEntry] = []


def reset_results[S: BaseModel](state: S, month: int) -> S:
    """An empty result list for `month` (called by `ledger.open_month`)."""
    return with_section(state, ResultsSection(month=month, entries=[]))


def append_result[S: BaseModel](
    state: S,
    *,
    choice: int,
    event_id: str,
    option: int,
    lines: list[ResultLine],
    current_before: int,
    current_after: int,
    savings_before: int,
    savings_after: int,
    flags_before: Iterable[str] | None = None,
) -> tuple[S, str]:
    """The state with one more entry for the open month, and the entry's id.
    `flags_before` is the playthrough's flags before the choice applied, stored sorted;
    None records none."""
    results = section(state, ResultsSection)
    entry = ResultEntry(
        id=f"{results.month}-{len(results.entries) + 1}",
        choice=choice,
        event_id=event_id,
        option=option,
        current_before=current_before,
        current_after=current_after,
        savings_before=savings_before,
        savings_after=savings_after,
        lines=lines,
        flags_before=None if flags_before is None else sorted(flags_before),
    )
    updated = results.model_copy(update={"entries": [*results.entries, entry]})
    return with_section(state, updated), entry.id


def result_ids(state: BaseModel) -> list[str]:
    """The ids of the open month's entries."""
    return [entry.id for entry in section(state, ResultsSection).entries]
