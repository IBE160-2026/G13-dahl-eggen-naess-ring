"""The content check (FR-58, AD-7): `python -m app.cli content check`.

Loads every version through the loader, so the schema gate is `check_item` on every
item, plus each frozen version's fingerprint. Then it runs FR-17's size gates on
each library with the minimums from the library's named config: regular events,
events per in-game year (not a follow-up, no required flags, an age range that
covers the year) and boomerang pairs. While a library is unfrozen the size gates
warn; once its manifest says `frozen: true` they fail.

Story 5.3 adds the offer gate beside them: every FR-18 row of the named config with offer
months has its offer message. It warns and fails the same way (the spine's playtest
minimum): v1 has no offer message yet, and each option's story adds its own.

Story 5.5 (#179) adds notes that never fail: for each follow-up, the months it would be
dropped in by its age range if pushed out past its regular month (`follow_up_notes`), and
which of `lists.yaml`'s LK20 aims the library's events cover (`lk20_note`). The follow-up
reachability rule itself is `check_item`'s and fails.
"""

from dataclasses import dataclass, field
from pathlib import Path

from app.shared.content.check import EffectHandlers, regular_take_months
from app.shared.content.loader import collect_content
from app.shared.engine.content_model import (
    MAX_AGE_MONTHS,
    MIN_AGE_MONTHS,
    NO_LK20,
    ConfigFigures,
    LibraryVersion,
    OfferArrival,
)
from app.shared.engine.follow_ups import may_take
from app.shared.engine.state import LAST_MONTH, age_in_months
from app.shared.engine.unlocks import offered_options

# The in-game years by the player's age (rule 11: game year k is age 14 + k).
GAME_AGES = tuple(range(MIN_AGE_MONTHS // 12, MAX_AGE_MONTHS // 12 + 1))


@dataclass(frozen=True)
class GateResult:
    library: str
    gate: str
    actual: int
    minimum: int
    # A failed gate fails the check only when the library is frozen.
    blocking: bool

    @property
    def passed(self) -> bool:
        return self.actual >= self.minimum


@dataclass
class CheckReport:
    errors: list[str] = field(default_factory=list)
    gates: list[GateResult] = field(default_factory=list)
    # What the check reports without failing (Story 5.5): pushed-out follow-ups, LK20.
    notes: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors and all(g.passed or not g.blocking for g in self.gates)

    def gate(self, library: str, gate: str) -> GateResult:
        return next(g for g in self.gates if g.library == library and g.gate == gate)

    def lines(self) -> list[str]:
        out = [f"ERROR {error}" for error in self.errors]
        for g in self.gates:
            status = "ok" if g.passed else ("FAIL" if g.blocking else "WARN")
            out.append(
                f"{status:<5} library/{g.library}: {g.gate}: {g.actual} (minimum {g.minimum})"
            )
        out += [f"NOTE  {note}" for note in self.notes]
        failed = sum(1 for g in self.gates if not g.passed and g.blocking)
        warned = sum(1 for g in self.gates if not g.passed and not g.blocking)
        verdict = "passed" if self.ok else "failed"
        out.append(
            f"content check {verdict}: {len(self.errors)} schema errors, "
            f"{failed} failed gates, {warned} warnings"
        )
        return out


def year_gate(age: int) -> str:
    return f"events at age {age}"


def size_gates(library: LibraryVersion, figures: ConfigFigures) -> list[GateResult]:
    # Regular events only: the gift event never counts toward a gate.
    events = library.regular_events
    blocking = library.manifest.frozen
    gates = [
        GateResult(
            library.name,
            "regular events",
            len(events),
            figures.check_min_regular_events.value,
            blocking,
        )
    ]
    for age in GAME_AGES:
        drawable = [
            e
            for e in events
            if not e.is_follow_up and not e.requires_flags and e.age.covers_year(age)
        ]
        gates.append(
            GateResult(
                library.name,
                year_gate(age),
                len(drawable),
                figures.check_min_events_per_year.value,
                blocking,
            )
        )
    pairs = {e.boomerang.pair for e in events if e.boomerang is not None and e.is_follow_up}
    gates.append(
        GateResult(
            library.name,
            "boomerang pairs",
            len(pairs),
            figures.check_min_boomerang_pairs.value,
            blocking,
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
    return GateResult(
        library.name,
        OFFER_GATE,
        len(rows & offered),
        len(rows),
        library.manifest.frozen,
    )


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


def lk20_note(library: LibraryVersion) -> str:
    """Which of `lists.yaml`'s LK20 aims the library's regular events cover (Story 5.5)."""
    aims = library.lists.lk20_codes
    used = {code for event in library.regular_events for code in event.lk20 if code != NO_LK20}
    covered = [code for code in aims if code in used]
    missing = [code for code in aims if code not in used]
    note = (
        f"library/{library.name}: LK20 aims covered: {len(covered)} of {len(aims)} "
        f"({', '.join(covered) or 'none'})"
    )
    return f"{note}; not covered: {', '.join(missing)}" if missing else note


def run_content_check(root: Path, effects: EffectHandlers) -> CheckReport:
    """The content check over `root`, with the kernel's effect table (AD-21)."""
    result = collect_content(root, effects)
    report = CheckReport(errors=list(result.errors))
    for library in result.content.libraries.values():
        config = result.content.configs[library.manifest.config]
        report.gates += size_gates(library, config.figures)
        report.gates.append(offer_gate(library, config.figures))
        report.notes += follow_up_notes(library, config.figures)
        report.notes.append(lk20_note(library))
    return report
