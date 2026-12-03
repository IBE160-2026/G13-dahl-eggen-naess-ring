"""The open month's results (AD-13). Pure.

A result is engine state, never rendered text: ids, integers and cause links that
`view()` renders from the pinned content. The kernel section `results` holds the open
month's entries; `ledger.open_month` resets it. An action's envelope names the entry it
appended by `result_id` (`"<month>-<n>"`).
"""

from pydantic import BaseModel, ConfigDict

from app.shared.engine.state import section, with_section


class ResultEntry(BaseModel):
    """What one choice did: the option, the money it moved and the balances around it."""

    model_config = ConfigDict(frozen=True)

    id: str
    # The choice's sequence number (AD-9), the cause of every effect below.
    choice: int
    event_id: str
    option: int
    saved: int
    spent: int
    current_before: int
    current_after: int
    savings_before: int
    savings_after: int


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
    saved: int,
    spent: int,
    current_before: int,
    current_after: int,
    savings_before: int,
    savings_after: int,
) -> tuple[S, str]:
    """The state with one more entry for the open month, and the entry's id."""
    results = section(state, ResultsSection)
    entry = ResultEntry(
        id=f"{results.month}-{len(results.entries) + 1}",
        choice=choice,
        event_id=event_id,
        option=option,
        saved=saved,
        spent=spent,
        current_before=current_before,
        current_after=current_after,
        savings_before=savings_before,
        savings_after=savings_after,
    )
    updated = results.model_copy(update={"entries": [*results.entries, entry]})
    return with_section(state, updated), entry.id


def result_ids(state: BaseModel) -> list[str]:
    """The ids of the open month's entries."""
    return [entry.id for entry in section(state, ResultsSection).entries]
