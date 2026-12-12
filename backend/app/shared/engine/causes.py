"""The cause-link check (F10, FR-36, AD-9). Pure.

Every krone and every result line has a cause: a choice, by its sequence number, or a
rule that moves money without one. `cause_link_errors(state)` lists every cause key in
the ledger's balance parts, its choice money and choice interest (Story 4.5), the open
month's ledger entries (Story 3.1) and their interest shares (Story 9.1), the open month's
results and wellbeing's choice totals (Story 2.7) that points nowhere: a `choice:<seq>`
with no choice record, or a `system:<name>` that isn't in `ledger.SYSTEM_CAUSES`. The
engine tests run it after every effect of every option, so a later story's effects are
checked the same way.
"""

from collections.abc import Iterator

from pydantic import BaseModel

from app.shared.engine.choices import ChoicesSection
from app.shared.engine.ledger import CHOICE, SYSTEM, SYSTEM_CAUSES, LedgerSection
from app.shared.engine.results import ResultsSection
from app.shared.engine.state import section
from app.shared.engine.wellbeing import WellbeingSection


def _causes(state: BaseModel) -> Iterator[tuple[str, str]]:
    """(where, cause key) for every cause the state holds."""
    book = section(state, LedgerSection)
    accounts = (
        ("current", book.current),
        ("savings", book.savings),
        ("bsu", book.bsu),
        ("card", book.card),
        ("family_loan", book.family_loan),
        ("consumer_loan", book.consumer_loan),
        ("payment_plan", book.payment_plan),
    )
    for account, balance in accounts:
        for cause in balance.parts:
            yield f"ledger.{account}.parts", cause
    for cause in book.choice_money:
        yield "ledger.choice_money", cause
    for cause in book.choice_interest:
        yield "ledger.choice_interest", cause
    for index, entry in enumerate(book.entries):
        yield f"ledger.entries[{index}]", entry.cause
        for cause in entry.shares:
            yield f"ledger.entries[{index}].shares", cause
    for entry in section(state, ResultsSection).entries:
        yield f"results[{entry.id}].choice", f"{CHOICE}:{entry.choice}"
        for index, line in enumerate(entry.lines):
            yield f"results[{entry.id}].lines[{index}]", line.cause
    for cause in section(state, WellbeingSection).choice_totals:
        yield "wellbeing.choice_totals", cause


def cause_link_errors(state: BaseModel) -> list[str]:
    """Every cause that points to no choice in the playthrough and to no known rule."""
    seqs = {record.seq for record in section(state, ChoicesSection).records}
    errors = []
    for where, cause in _causes(state):
        kind, _, rest = cause.partition(":")
        if kind == CHOICE and rest.isdigit() and int(rest) in seqs:
            continue
        if kind == SYSTEM and rest in SYSTEM_CAUSES:
            continue
        errors.append(f"{where}: {cause!r} points to no choice and no rule")
    return errors
