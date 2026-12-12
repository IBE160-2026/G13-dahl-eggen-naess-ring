"""The playtest records by tester code (FR-50, AD-15, Story 10.2), for
`python -m app.cli playtest export`.

`read_snapshot` reads every record, the account's `is_test` and the tester code in one
query: `playtest_records LEFT JOIN users LEFT JOIN tester_codes`, the code found once,
here, through `users.email = tester_codes.normalized_address`. The caller runs it in one
`REPEATABLE READ`, read-only transaction, together with `testers_left`.

`build` validates every row as a `Record` and renders the whole document before the
caller writes anything:

    {"testers_left": n, "testers": [{"code": ..., <Record fields>}, ...]}

- An entry is the code plus `Record.model_dump(mode="json")` without the two working
  fields, and each playthrough without its working field `planned_month` (#299), so
  fields later stories add to `Record` come along by themselves.
- A test account (`users.is_test`) is skipped as a test account, whether it has a code or
  not; a record with no user or no code is skipped as "no code". exported + skipped =
  rows read.
- Entries are sorted by code. JSON as `render_fixture` writes it: indent 2, sorted keys,
  non-ASCII kept, a final newline.

The document holds codes and metric fields only: never an email address, a nickname or
an account id (NFR-3).
"""

import json
from dataclasses import dataclass
from typing import Any

from pydantic import ValidationError
from sqlalchemy import Row, select
from sqlalchemy.ext.asyncio import AsyncConnection

from app.features.playtest.models import PlaytestCounter, PlaytestRecord, TesterCode
from app.features.playtest.records import COUNTER_ID, Record
from app.shared.persistence.models import User

# The hook's working state, not a metric: SM-6 uses `play_days`, and SM-11 and CM-5 use
# each playthrough's `year_seconds`.
WORKING_FIELDS = frozenset({"last_action_at", "last_month"})
# A playthrough's working field (#299): the month the plan time counts for, not a metric.
ENTRY_WORKING_FIELDS = frozenset({"planned_month"})


class InvalidRow(Exception):
    """A record failed `Record` validation. Carries no row data (NFR-3)."""


@dataclass(frozen=True)
class Snapshot:
    rows: list[Row[Any]]
    testers_left: int


@dataclass(frozen=True)
class Export:
    document: str
    exported: int
    skipped_test: int
    skipped_no_code: int

    @property
    def read(self) -> int:
        return self.exported + self.skipped_test + self.skipped_no_code


async def read_snapshot(connection: AsyncConnection) -> Snapshot:
    """Every record with its account's `is_test` and its code, and `testers_left`."""
    records = PlaytestRecord.__table__
    joined = records.outerjoin(User, User.id == records.c.account_id).outerjoin(
        TesterCode, TesterCode.normalized_address == User.email
    )
    rows = (
        await connection.execute(
            # Every `Record` field by name: a field a later story adds with no column
            # fails here, instead of being exported as its default.
            select(
                *(records.c[name] for name in Record.model_fields),
                User.is_test,
                TesterCode.code,
            ).select_from(joined)
        )
    ).all()
    testers_left = await connection.scalar(
        select(PlaytestCounter.testers_left).where(PlaytestCounter.id == COUNTER_ID)
    )
    return Snapshot(rows=list(rows), testers_left=testers_left or 0)


def _record(row: Row[Any]) -> Record:
    try:
        return Record.model_validate({name: getattr(row, name) for name in Record.model_fields})
    except ValidationError:
        # `from None`: pydantic's message would quote the row's values.
        raise InvalidRow from None


def entry(code: str, record: Record) -> dict[str, Any]:
    """One tester in the export: the code and the record's metric fields."""
    exclude: dict[str, Any] = dict.fromkeys(WORKING_FIELDS, True)
    exclude["playthroughs"] = {"__all__": set(ENTRY_WORKING_FIELDS)}
    return {"code": code, **record.model_dump(mode="json", exclude=exclude)}


def render(testers_left: int, entries: list[dict[str, Any]]) -> str:
    document = {"testers_left": testers_left, "testers": entries}
    return json.dumps(document, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def build(snapshot: Snapshot) -> Export:
    """The whole document, built in memory. Raises `InvalidRow` when any row fails
    validation, so nothing is written."""
    entries: list[dict[str, Any]] = []
    skipped_test = skipped_no_code = 0
    for row in snapshot.rows:
        record = _record(row)
        if row.is_test:
            skipped_test += 1
        elif row.code is None:
            skipped_no_code += 1
        else:
            entries.append(entry(row.code, record))
    entries.sort(key=lambda e: e["code"])
    return Export(
        document=render(snapshot.testers_left, entries),
        exported=len(entries),
        skipped_test=skipped_test,
        skipped_no_code=skipped_no_code,
    )
