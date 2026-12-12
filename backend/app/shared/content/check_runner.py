"""The content check (FR-58, AD-7): `python -m app.cli content check`.

Loads every version through the loader, so the schema gate is `check_item` on every
item, plus each frozen version's fingerprint. Then it runs the library gates on each
library with the minimums from the library's named config, and, when the caller passes
them, the seeded runs' gates on each candidate (play) library (`app.seeded_runs`, run
from `cli.py`, Story 8.11). Schema errors always fail.

Every gate has an id and a kind (Story 8.11, AD-7):

- `open_option` (`open_options`): the views and the engine agree on an open option
  (FR-48). It always fails the check.
- `minimum`: the playtest minimum (PRD §4.4): every offer message (`offer_messages`), a
  crisis event for each rule 8 trigger at each age it can occur (`crisis_events`, FR-32b,
  Story 10.3), goal reachability, the hollow win and the empty active months (from the
  seeded runs).
- `size` and `variety`: the library's size and its replay variety (FR-17, FR-43, FR-55).

The playtest minimum has eight parts (`PLAYTEST_MINIMUM`), none of them waivable. Two have
no gate line: `schema` (every item's schema, the loader's errors) and `basic_activities`
(FR-53, the library rule `activity_errors`) are schema errors that always fail; their ids
exist only so a waiver of them is refused by name (Story 10.3).

While a library is unfrozen only the open-option gate fails; every other gate warns. From
`frozen: true` every gate fails, except a size or variety gate whose id the manifest
lists in `waived_gates`: it still reports, as `WARN … (waived)`. The check refuses a
waiver of an unknown id or of a part of the playtest minimum (a schema error). A frozen
library also needs a frozen config (the loader, AD-7, NFR-4). A gate is
`at_least` or `at_most` its limit; a skipped gate (a seeded run the kernel can't play
yet) never passes, so it warns while unfrozen and fails once frozen.

The library gates: FR-17's regular events, events per in-game year (not a follow-up, no
required flags, an age range that covers the year, and an opener only in a year it can be
drawn in, #378), boomerang pairs, invitation activities, invitations per in-game year
(an age range that covers the year), the crisis events per rule 8 trigger and age (a
cell only the `general` fallback covers is missing), and every listed mechanism with a regular event
before 18 and one from 18 (the before side waived for the credit card and consumer loans
while their FR-18 rows open at 18 or later: «where its rules allow it»). Story 5.3's offer
gate: every FR-18 row of the named config with offer months has its offer message.

Notes never fail (Story 5.5, #179): for each follow-up, the months it would be dropped in
by its age range if pushed out past its regular month (`follow_up_notes`), and a
follow-up its opener's opening option blocks (`blocked_follow_up_notes`, #386). Reports never
fail either (FR-58): LK20 coverage over every event, the gift event included
(`lk20_report`), and the seeded runs' reports.
"""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path
from types import MappingProxyType
from typing import Literal

from app.shared.content.check import (
    INVITATION_ACTIVITIES_MIN,
    EffectHandlers,
    opener_months,
    option_flags,
    regular_take_months,
)
from app.shared.content.loader import collect_content
from app.shared.engine.content_model import (
    ADULT_FROM_MONTHS,
    ADULT_TRIGGERS,
    CRISIS_TRIGGERS,
    MAX_AGE_MONTHS,
    MIN_AGE_MONTHS,
    NO_LK20,
    ConfigFigures,
    ContentSet,
    CrisisEvent,
    DrawnArrival,
    Event,
    LibraryVersion,
    OfferArrival,
)
from app.shared.engine.follow_ups import may_take
from app.shared.engine.state import LAST_MONTH, age_in_months
from app.shared.engine.unlocks import offered_options

# The in-game years by the player's age (rule 11: game year k is age 14 + k).
GAME_AGES = tuple(range(MIN_AGE_MONTHS // 12, MAX_AGE_MONTHS // 12 + 1))
# The age the before/after side of the mechanism gate turns at (FR-17).
ADULT_AGE = 18

GateKind = Literal["open_option", "minimum", "size", "variety"]
# Every gate the check knows, by id, with its kind (AD-7).
GATE_KINDS: Mapping[str, GateKind] = MappingProxyType(
    {
        "open_options": "open_option",
        "offer_messages": "minimum",
        "crisis_events": "minimum",
        "goal_reachability": "minimum",
        "hollow_win": "minimum",
        "months_without_event": "minimum",
        "regular_events": "size",
        "events_per_year": "size",
        "boomerang_pairs": "size",
        "follow_ups_per_run": "size",
        "mechanisms_around_18": "size",
        "invitation_activities": "size",
        "invitations_per_year": "size",
        "months_without_invitation": "variety",
        "random_pair_overlap": "variety",
        "same_seed_follow_up": "variety",
    }
)
# The gates a frozen manifest may waive: size and variety only, never the playtest minimum.
WAIVABLE_GATES: frozenset[str] = frozenset(
    gate for gate, kind in GATE_KINDS.items() if kind in ("size", "variety")
)
# The playtest minimum's eight parts (AD-7, PRD §4.4), never waivable. `schema` and
# `basic_activities` are schema errors with no gate line (Story 10.3).
PLAYTEST_MINIMUM: frozenset[str] = frozenset(
    {
        "schema",
        "open_options",
        "goal_reachability",
        "hollow_win",
        "months_without_event",
        "offer_messages",
        "crisis_events",
        "basic_activities",
    }
)
# Rule 8's triggers and the game years each can occur in (FR-32b): below zero from 15, the
# card's two from 18, when the card opens. The gate and `seeded_runs.crisis_coverage` (the
# report) both read this table, and both judge a cell by `crisis_year_covered` (#499).
CRISIS_TRIGGER_AGES: tuple[tuple[str, tuple[int, ...]], ...] = tuple(
    (
        trigger,
        tuple(
            age
            for age in GAME_AGES
            if trigger not in ADULT_TRIGGERS or age * 12 >= ADULT_FROM_MONTHS
        ),
    )
    for trigger in CRISIS_TRIGGERS
    if trigger != "general"
)
# The mechanisms whose before-18 side is waived while their FR-18 row opens at 18 or later.
ADULT_MECHANISMS: Mapping[str, str] = MappingProxyType(
    {"credit_card": "credit_card", "consumer_loans": "consumer_loan"}
)

Number = int | Fraction


def _number(value: Number) -> str:
    if isinstance(value, Fraction) and value.denominator != 1:
        return f"{float(value):.2f}"
    return str(int(value))


@dataclass(frozen=True)
class GateResult:
    library: str
    # The gate's id (`GATE_KINDS`), the name a waiver uses.
    id: str
    # What the line shows: the id, or a label (`events at age 15`).
    gate: str
    actual: Number
    limit: Number
    kind: GateKind
    # The library's manifest says `frozen: true`.
    frozen: bool
    # The id is waivable and in the manifest's `waived_gates`.
    waived: bool = False
    at_most: bool = False
    # Why the gate couldn't be measured (a run the kernel can't play yet); never passes.
    skipped: str | None = None
    # A run the gate reads stopped (Story 8.11); never passes.
    stopped: str | None = None
    detail: str | None = None

    @property
    def passed(self) -> bool:
        if self.skipped is not None or self.stopped is not None:
            return False
        return self.actual <= self.limit if self.at_most else self.actual >= self.limit

    @property
    def blocking(self) -> bool:
        """Whether failing this gate fails the check (AD-7)."""
        return self.kind == "open_option" or (self.frozen and not self.waived)

    @property
    def failed(self) -> bool:
        return not self.passed and self.blocking

    @property
    def status(self) -> str:
        if self.passed:
            return "ok"
        if self.blocking:
            return "FAIL"
        return "SKIP" if self.skipped is not None else "WARN"

    def line(self) -> str:
        name = self.gate if self.gate == self.id else f"{self.gate} [{self.id}]"
        if self.skipped is not None:
            body = f"skipped: {self.skipped}"
        else:
            bound = "at most" if self.at_most else "minimum"
            body = f"{_number(self.actual)} ({bound} {_number(self.limit)})"
        if self.stopped is not None:
            body += f"; the run stopped: {self.stopped}"
        if self.detail:
            body += f"; {self.detail}"
        if self.waived and self.frozen and not self.passed:
            body += " (waived)"
        return f"{self.status:<5} library/{self.library}: {name}: {body}"


def make_gate(
    library: LibraryVersion,
    gate_id: str,
    actual: Number,
    limit: Number,
    *,
    label: str | None = None,
    at_most: bool = False,
    skipped: str | None = None,
    stopped: str | None = None,
    detail: str | None = None,
) -> GateResult:
    """A gate of `library`, its kind from `GATE_KINDS` and its blocking from the manifest."""
    manifest = library.manifest
    return GateResult(
        library=library.name,
        id=gate_id,
        gate=label or gate_id,
        actual=actual,
        limit=limit,
        kind=GATE_KINDS[gate_id],
        frozen=manifest.frozen,
        waived=gate_id in WAIVABLE_GATES and gate_id in manifest.waived_gates,
        at_most=at_most,
        skipped=skipped,
        stopped=stopped,
        detail=detail,
    )


@dataclass
class RunResults:
    """What the seeded runs give a library: their gates and their reports."""

    gates: list[GateResult] = field(default_factory=list)
    reports: list[str] = field(default_factory=list)


# The seeded runs of one candidate library (`app.seeded_runs`, passed in by `cli.py`).
LibraryRuns = Callable[[ContentSet, LibraryVersion], RunResults]


@dataclass
class CheckReport:
    errors: list[str] = field(default_factory=list)
    gates: list[GateResult] = field(default_factory=list)
    # What the check notes without failing (Story 5.5): pushed-out follow-ups.
    notes: list[str] = field(default_factory=list)
    # What the check reports without failing (FR-58): LK20, the seeded runs' reports.
    reports: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors and not any(g.failed for g in self.gates)

    def gate(self, library: str, gate: str) -> GateResult:
        """The gate of `library` shown as `gate`, or else the first with that id."""
        mine = [g for g in self.gates if g.library == library]
        return next((g for g in mine if g.gate == gate), None) or next(
            g for g in mine if g.id == gate
        )

    def lines(self) -> list[str]:
        out = [f"ERROR {error}" for error in self.errors]
        out += [g.line() for g in self.gates]
        out += [f"NOTE  {note}" for note in self.notes]
        out += [f"REPORT {report}" for report in self.reports]
        failed = sum(1 for g in self.gates if g.failed)
        warned = sum(1 for g in self.gates if not g.passed and not g.blocking)
        verdict = "passed" if self.ok else "failed"
        out.append(
            f"content check {verdict}: {len(self.errors)} schema errors, "
            f"{failed} failed gates, {warned} warnings"
        )
        return out


def year_gate(age: int) -> str:
    return f"events at age {age}"


def invitation_year_gate(age: int) -> str:
    return f"invitations at age {age}"


def _drawable_in_year(event: Event, age: int, figures: ConfigFigures) -> bool:
    """A drawable event of year `age`: not a follow-up, no required flags, an age range
    that covers the year, and an opener only with a month in that year it can be drawn
    in (#378)."""
    if event.is_follow_up or event.requires_flags or not event.age.covers_year(age):
        return False
    if event.boomerang is None:
        return True
    return bool(opener_months(event, figures, age))


def size_gates(library: LibraryVersion, figures: ConfigFigures) -> list[GateResult]:
    # Regular events only: the gift event never counts toward a gate.
    events = library.regular_events
    gates = [
        make_gate(
            library,
            "regular_events",
            len(events),
            figures.check_min_regular_events.value,
            label="regular events",
        )
    ]
    for age in GAME_AGES:
        drawable = [e for e in events if _drawable_in_year(e, age, figures)]
        gates.append(
            make_gate(
                library,
                "events_per_year",
                len(drawable),
                figures.check_min_events_per_year.value,
                label=year_gate(age),
            )
        )
    pairs = {e.boomerang.pair for e in events if e.boomerang is not None and e.is_follow_up}
    gates.append(
        make_gate(
            library,
            "boomerang_pairs",
            len(pairs),
            figures.check_min_boomerang_pairs.value,
            label="boomerang pairs",
        )
    )
    return gates


OFFER_GATE = "offer rows with a message"


def offer_gate(library: LibraryVersion, figures: ConfigFigures) -> GateResult:
    """How many of the config's FR-18 rows with offer months have an offer message in the
    library, against how many there are (Story 5.3)."""
    offered = {
        message.arrival.option
        for message in library.messages.values()
        if isinstance(message.arrival, OfferArrival)
    }
    rows = offered_options(figures.unlock_table.value)
    return make_gate(library, "offer_messages", len(rows & offered), len(rows), label=OFFER_GATE)


def invitation_gates(library: LibraryVersion, figures: ConfigFigures) -> list[GateResult]:
    """FR-17: the invitation activities, and per in-game year the invitations whose age
    range covers it (Story 8.11, #392)."""
    activities = [a for a in library.activities.values() if a.availability == "invitation"]
    gates = [
        make_gate(
            library,
            "invitation_activities",
            len(activities),
            INVITATION_ACTIVITIES_MIN,
            label="invitation activities",
        )
    ]
    invitations = [
        message.arrival
        for message in library.messages.values()
        if message.kind == "invitation" and isinstance(message.arrival, DrawnArrival)
    ]
    for age in GAME_AGES:
        covering = [arrival for arrival in invitations if arrival.age.covers_year(age)]
        gates.append(
            make_gate(
                library,
                "invitations_per_year",
                len(covering),
                figures.check_min_invitations_per_year.value,
                label=invitation_year_gate(age),
            )
        )
    return gates


CRISIS_GATE = "crisis events per trigger and age"


def crisis_year_covered(
    events: Sequence[CrisisEvent], trigger: str, age: int, *, fallback: bool = False
) -> bool:
    """True when every month of the game year `age` is inside the age range of some crisis
    event of `trigger` (two events may split a year), the rule of the gate and the report
    (#499). With `fallback` the `general` events count too, which the report calls
    `via fallback`; the gate never does."""
    triggers = {trigger, "general"} if fallback else {trigger}
    ranges = [event.age for event in events if event.trigger in triggers]
    return all(
        any(r.from_months <= month <= r.to_months for r in ranges)
        for month in range(age * 12, age * 12 + 12)
    )


def crisis_gate(library: LibraryVersion) -> GateResult:
    """FR-32b, #406: each rule 8 trigger at each game year it can occur in is covered by
    the trigger's own crisis events (`crisis_year_covered`). A cell only the `general`
    fallback covers counts as missing: each trigger needs its own event at each age."""
    events = library.crisis_events
    cells = [(trigger, age) for trigger, ages in CRISIS_TRIGGER_AGES for age in ages]
    missing = [
        f"{trigger} at {age}"
        for trigger, age in cells
        if not crisis_year_covered(events, trigger, age)
    ]
    return make_gate(
        library,
        "crisis_events",
        len(cells) - len(missing),
        len(cells),
        label=CRISIS_GATE,
        detail=f"missing: {', '.join(missing)}" if missing else None,
    )


def mechanism_gate(library: LibraryVersion, figures: ConfigFigures) -> GateResult:
    """FR-17: every listed mechanism has a regular event reaching below 18 and one
    reaching 18 or later. The before side is waived for a mechanism of `ADULT_MECHANISMS`
    while its FR-18 row opens at 18 or later."""
    rows = {row.option: row for row in figures.unlock_table.value}
    adult = ADULT_AGE * 12
    missing = []
    for mechanism in library.lists.mechanisms:
        events = [e for e in library.regular_events if mechanism in e.mechanisms]
        row = rows.get(ADULT_MECHANISMS.get(mechanism, ""))
        before = (row is not None and row.age >= ADULT_AGE) or any(
            e.age.from_months < adult for e in events
        )
        after = any(e.age.to_months >= adult for e in events)
        sides = [side for side, met in (("before 18", before), ("from 18", after)) if not met]
        if sides:
            missing.append(f"{mechanism} ({' and '.join(sides)})")
    listed = len(library.lists.mechanisms)
    return make_gate(
        library,
        "mechanisms_around_18",
        listed - len(missing),
        listed,
        label="mechanisms before and after 18",
        detail=f"missing: {', '.join(missing)}" if missing else None,
    )


def waiver_errors(library: LibraryVersion) -> list[str]:
    """A waiver names a known gate, and only a size or variety gate, in a frozen library:
    only the freeze PR adds them (AD-7). A part of the playtest minimum is refused by name,
    also `schema` and `basic_activities`, which have no gate line (Story 10.3)."""
    errors = []
    where = f"library/{library.name}/manifest.yaml: waived_gates"
    if library.manifest.waived_gates and not library.manifest.frozen:
        errors.append(
            f"{where}: only a frozen library may waive gates; the freeze PR adds them (AD-7)"
        )
    for gate in library.manifest.waived_gates:
        if gate in PLAYTEST_MINIMUM:
            errors.append(f"{where}: {gate!r} can't be waived; it is part of the playtest minimum")
        elif gate not in WAIVABLE_GATES:
            known = ", ".join(sorted(WAIVABLE_GATES))
            errors.append(
                f"{where}: {gate!r} isn't a gate of the content check (it can waive: {known})"
            )
    return errors


def follow_up_notes(library: LibraryVersion, figures: ConfigFigures) -> list[str]:
    """For each follow-up with one opener: the months after its latest regular month
    that it may take if pushed out, where its age range would drop it (Story 5.5). A
    follow-up that fits every such month gets no note."""
    notes = []
    for event in library.regular_events:
        if not event.is_follow_up or event.boomerang is None:
            continue
        pair = library.boomerang_pair(event.boomerang.pair)
        if pair is None:
            continue
        regular = regular_take_months(pair[0], figures)
        if not regular:
            continue
        dropped = [
            month
            for month in range(regular[-1] + 1, LAST_MONTH + 1)
            if may_take(figures, month)
            and not event.age.from_months <= age_in_months(month) <= event.age.to_months
        ]
        if not dropped:
            continue
        where = ", ".join(str(month) for month in dropped)
        notes.append(
            f"library/{library.name}: follow-up {event.id}: if pushed out, its age range "
            f"drops it in {where}"
        )
    return notes


def _cleared_flags(library: LibraryVersion) -> frozenset[str]:
    """The content flags some event option or open option of the library clears."""
    refs = [ref for event in library.regular_events for o in event.options for ref in o.effects]
    refs += [ref for item in library.options.values() for ref in item.effects]
    return frozenset(
        flag
        for ref in refs
        if ref.typed is not None
        and (flag := ref.typed.changed_flag()) is not None
        and flag not in ref.typed.flags_set()
    )


def blocked_follow_up_notes(library: LibraryVersion) -> list[str]:
    """A follow-up that blocks a flag set by an option of its opener that opens it, unless
    some item of the library clears that flag: the engine would drop it each time that
    option opens it (Story 8.11, #386). The engine opens a pair when the option sets any
    flag the follow-up requires (`phone`'s `propose_follow_ups`) and lets it arrive only
    with all of them set and none it blocks (`follow_ups._drop_reason`), so the note fires
    on that overlap. A note, never a schema error: later items can clear flags, and a
    static rule that wrongly failed valid content would fail every PR before the freeze.
    The seeded runs report the drops it causes."""
    cleared = _cleared_flags(library)
    notes = []
    for event in library.regular_events:
        if not event.is_follow_up or event.boomerang is None or not event.requires_flags:
            continue
        pair = library.boomerang_pair(event.boomerang.pair)
        if pair is None:
            continue
        opener, required = pair[0], set(event.requires_flags)
        blocking = set(event.blocks_flags) - cleared
        for index, option in enumerate(opener.options):
            flags = option_flags(option)
            blocked = sorted(flags & blocking) if required & flags else []
            if blocked:
                notes.append(
                    f"library/{library.name}: follow-up {event.id}: option {index} of its "
                    f"opener {opener.id} opens it and sets {', '.join(blocked)}, which it "
                    "blocks, so it would always be dropped after that option"
                )
    return notes


def lk20_report(library: LibraryVersion) -> str:
    """Which of `lists.yaml`'s LK20 aims the library's events cover, the gift event
    included (Story 5.5; Story 8.11, #378)."""
    aims = library.lists.lk20_codes
    used = {code for event in library.events.values() for code in event.lk20 if code != NO_LK20}
    covered = [code for code in aims if code in used]
    missing = [code for code in aims if code not in used]
    note = (
        f"library/{library.name}: LK20 aims covered: {len(covered)} of {len(aims)} "
        f"({', '.join(covered) or 'none'})"
    )
    return f"{note}; not covered: {', '.join(missing)}" if missing else note


def run_content_check(
    root: Path, effects: EffectHandlers, runs: LibraryRuns | None = None
) -> CheckReport:
    """The content check over `root`, with the kernel's effect table (AD-21), and with
    `runs`, the seeded runs on each candidate library."""
    result = collect_content(root, effects)
    report = CheckReport(errors=list(result.errors))
    content = result.content
    for library in content.libraries.values():
        config = content.configs[library.manifest.config]
        report.errors += waiver_errors(library)
        report.gates += size_gates(library, config.figures)
        report.gates.append(offer_gate(library, config.figures))
        report.gates.append(crisis_gate(library))
        report.gates += invitation_gates(library, config.figures)
        report.gates.append(mechanism_gate(library, config.figures))
        report.notes += follow_up_notes(library, config.figures)
        report.notes += blocked_follow_up_notes(library)
        report.reports.append(lk20_report(library))
    if runs is not None:
        for library in content.candidate_libraries:
            played = runs(content, library)
            report.gates += played.gates
            report.reports += played.reports
    return report
