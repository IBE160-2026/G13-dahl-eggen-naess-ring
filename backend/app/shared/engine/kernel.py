"""The kernel's registration tables (AD-21). Pure: no I/O, no settings.

Slices register through `contribute(builder)` in their `contrib.py`, called by
`registry.build_kernel()`; nothing registers at module level. The builder records
which slice made each registration, and `build()` freezes them into one `Kernel`
and composes the three models the shell needs: `GameState` from the state sections,
`GameRequest` (`game_request_type`) with the one action union, and `PlayerView`
from the view parts. Every registration in an order carries a unique explicit
`order`, so the import order in `registry.py` never matters; a duplicate order or
key raises `KernelError`. `backend/tests/kernel_order.txt` is the golden listing.

Story 2.2 adds the extension points the start needs: state sections, actions, start
hooks, facts and view parts. Story 2.3 adds the kernel's own sections (`draws`,
`ledger`, `choices`, `results`) and slice actions with their handlers. Story 1.7 adds
the shell hooks: on-account-deleted hooks and daily jobs, owned by a slice. Story 1.8
adds the sign-up guards (a shell hook) and the slices' CLI commands. Story 10.1 adds the
on-action hooks and the extra locks, the pipeline's shell hooks (AD-15). Story 2.5 adds the
kernel's `selection` section and the effect handlers: each option effect kind has one
handler, registered by the slice `lists.yaml` names as its owner. Story 2.6 adds the
month loop's points: the month-step slots (`MONTH_STEPS`, the spine's AD-21 table, each
`run(state, ctx, month) -> state`), the continue guards and the selection proposers, and
every action member declares whether its effect starts next month. Story 2.7 adds the
kernel's `wellbeing` section and its continue-phase step. Story 2.9 adds the seed
scenarios (AD-21 «CLI, jobs, seeds»): named test users the seed CLI makes by scripted
play through the pipeline. Story 3.1 adds the view rows
(AD-21): `add_row(row_slot, order, build)` puts a slice's row into a shared surface the
kernel defines (`ROW_SLOTS`; first «Denne måneden»'s chips on Hjem, `hub_month`). The
others come with the stories that first need them. Story 5.2 adds the proposer kind
`message` and the kernel's `messages` section, which only the selection step writes.
Story 4.4 adds the kernel's `triggers` section and its continue-phase step (rule 8).
Story 5.5 adds the proposer kind `follow_up` and the kernel's `follow_ups` section (the
boomerang schedule), which only the selection step writes. Story 9.4 adds the upcoming
costs (FR-57): `add_upcoming_costs(order, provide)`, where `provide(state, ctx) ->
[UpcomingCost]` lists what the open phase of M + 1 will charge, never draws and never
writes; `pipeline.upcoming_costs` runs them once per view. Story 7.7 adds the crisis options
(`add_crisis_options(order, provide)`, `provide(state, ctx) -> [CrisisOption]`) and the
after-action hooks (`add_after_action(order, hook)`).

Shell hooks are typed with `Any` for the session, the settings and the CLI's parser
and args, so the kernel imports no sqlalchemy, argparse types or settings.
"""

import re
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from types import MappingProxyType
from typing import Annotated, Any, Union, get_args, get_type_hints
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, create_model

from app.shared.engine.actions import ContinueAction, EndEarlyAction, StartAction
from app.shared.engine.choices import ChoicesSection
from app.shared.engine.content_model import EffectParams
from app.shared.engine.context import EffectTable
from app.shared.engine.crisis_options import CrisisOptions
from app.shared.engine.draws import DrawStore
from app.shared.engine.facts import FACTS
from app.shared.engine.follow_ups import FollowUpsSection
from app.shared.engine.goals import GoalsSection
from app.shared.engine.ledger import LedgerSection
from app.shared.engine.results import ResultsSection
from app.shared.engine.selection import (
    PROPOSER_KINDS,
    MessagesSection,
    Propose,
    SelectionSection,
)
from app.shared.engine.state import CORE, GameCore
from app.shared.engine.triggers import TriggersSection
from app.shared.engine.upcoming import Upcoming
from app.shared.engine.view import (
    HUB_MONTH,
    HUB_SUMMARY,
    RECAP_FACTS,
    YEAR_END_CHANGED,
    YEAR_END_MONEY,
    ChangedRow,
    FactRow,
    HubChipView,
    MonthSummaryRow,
    ViewBase,
    YearMoneyRow,
)
from app.shared.engine.wellbeing import WellbeingSection

# The owner of the kernel's own registrations.
KERNEL = "kernel"
CORE_SECTION_ORDER = 0
# The kernel's other sections, each written only through its own module's functions.
KERNEL_SECTIONS: tuple[tuple[str, type[BaseModel], int], ...] = (
    ("draws", DrawStore, CORE_SECTION_ORDER + 1),
    ("ledger", LedgerSection, CORE_SECTION_ORDER + 2),
    ("choices", ChoicesSection, CORE_SECTION_ORDER + 3),
    ("results", ResultsSection, CORE_SECTION_ORDER + 4),
    ("selection", SelectionSection, CORE_SECTION_ORDER + 5),
    ("wellbeing", WellbeingSection, CORE_SECTION_ORDER + 6),
    # Story 5.2: the messages that arrived, written only by the selection step (AD-8).
    ("messages", MessagesSection, CORE_SECTION_ORDER + 7),
    # Story 3.6: rule 13's window and check, written only through `goals.py`.
    ("goals", GoalsSection, CORE_SECTION_ORDER + 8),
    # Story 4.4: rule 8's triggers at the last two month-ends, written only through
    # `triggers.py`.
    ("triggers", TriggersSection, CORE_SECTION_ORDER + 9),
    # Story 5.5: the boomerang follow-ups scheduled, written only by the selection step
    # (AD-8).
    ("follow_ups", FollowUpsSection, CORE_SECTION_ORDER + 10),
)
_KIND = re.compile(r"^[a-z][a-z0-9_]*$")

# The month loop (AD-4, AD-21), phase by phase in the spine's order. Each entry is a slot
# a slice registers `run(state, ctx, month)` handlers in, by `order`, or one of the
# kernel's own steps. A slot with no handler is a no-op. Continue runs the `continue`
# phase for month M, then the kernel closes M; after month 60 it runs `after_last` with
# month = 60 and the life is completed; otherwise it opens M + 1 and runs the `open`
# phase for M + 1, ending with the selection step. `december_bsu` runs in December only.
# The kernel step `wellbeing` follows the planned activities (rule 12, Story 2.7; together
# they are AD-4's `apply_plan`). Story 3.6 adds `record_month_end` after the close
# (`goals.record_month_end`, from month 49) and `goal_check` after month 60, before the
# ending (`goals.check`, stored as `goal_result`, which the ending reads). Story 4.4 adds
# the kernel step `triggers` before the close (rule 8, `triggers.record_triggers`: the
# triggers true at the month's end, which the loss check after month 60 reads); the
# `ending` slot is `year`'s (Story 4.4).
OPEN, CONTINUE, AFTER_LAST = "open", "continue", "after_last"
SLOT, KERNEL_STEP = "slot", "kernel_step"
MONTH_STEPS: tuple[tuple[str, str, str], ...] = (
    (OPEN, SLOT, "income"),
    (OPEN, SLOT, "tax"),
    (OPEN, SLOT, "fixed_costs"),
    (OPEN, SLOT, "everyday_costs"),
    (OPEN, SLOT, "unexpected_expense"),
    (OPEN, SLOT, "debt"),
    (OPEN, SLOT, "savings_interest"),
    (OPEN, SLOT, "crisis_recheck"),
    (OPEN, KERNEL_STEP, "selection"),
    (CONTINUE, SLOT, "planned_activities"),
    (CONTINUE, KERNEL_STEP, "wellbeing"),
    (CONTINUE, SLOT, "december_bsu"),
    (CONTINUE, KERNEL_STEP, "triggers"),
    (CONTINUE, KERNEL_STEP, "close_month"),
    (CONTINUE, KERNEL_STEP, "record_month_end"),
    (AFTER_LAST, KERNEL_STEP, "goal_check"),
    (AFTER_LAST, SLOT, "ending"),
)
MONTH_SLOTS: tuple[str, ...] = tuple(name for _, kind, name in MONTH_STEPS if kind == SLOT)
DECEMBER_SLOT = "december_bsu"

# The view-row slots (AD-21): shared surfaces whose rows come from the slices, each slot
# with its row model; a row is `build(vctx) -> Model | None`, in `order`. `build()` checks
# each row's declared return type once, so `view()` takes the rows as they come. Story
# 3.1: `hub_month`, the chips under «Denne måneden» on Hjem. Story 4.1: `year_end.changed`,
# the year end's «Hva endret seg i år». Story 3.2: `year_end.money`, the lines under the
# year end's money chips. Story 4.3: `recap.facts`, the recap's facts card. Story 3.3:
# `hub_summary`, «Hva gikk pengene til?» on Hjem. The ending joins with its story.
ROW_SLOTS: dict[str, type[BaseModel]] = {
    HUB_MONTH: HubChipView,
    HUB_SUMMARY: MonthSummaryRow,
    YEAR_END_CHANGED: ChangedRow,
    YEAR_END_MONEY: YearMoneyRow,
    RECAP_FACTS: FactRow,
}
_ROW_SLOT_PLACES = {row_slot: place for place, row_slot in enumerate(ROW_SLOTS)}


class KernelError(Exception):
    """A registration the kernel refuses (duplicate, unknown point, ...)."""


@dataclass(frozen=True, slots=True)
class SectionRegistration:
    name: str
    model: type[BaseModel]
    order: int
    owner: str


@dataclass(frozen=True, slots=True)
class ActionRegistration:
    type: str
    model: type[BaseModel]
    owner: str
    # `handler(state, action, ctx) -> state`; None only for the kernel's own members,
    # which the pipeline handles itself.
    handler: Callable[..., BaseModel] | None = None
    # Its effect starts next month (FR-49): in month 60 the view lists it as having none.
    starts_next_month: bool = False
    # A month-plan action (Story 6.1, AD-4, #123): it carries `plan_version`, which the
    # pipeline checks before the handler (`409 plan_changed`) and raises by 1 after it.
    plan_action: bool = False
    # Its handler refuses it in month 60 because of the month alone (`invalid_option`;
    # `ask_hours` from month 59), so the view's month-60 list leaves it out (#505).
    refused_in_last_month: bool = False


@dataclass(frozen=True, slots=True)
class StartHook:
    order: int
    on_start: Callable[..., BaseModel]
    owner: str


@dataclass(frozen=True, slots=True)
class FactProvider:
    name: str
    order: int
    provide: Callable[[BaseModel], object]
    owner: str


@dataclass(frozen=True, slots=True)
class MonthStep:
    """A handler in a month-step slot: `run(state, ctx, month) -> state`, writing only its
    owner's section and the kernel's open ones (AD-21)."""

    slot: str
    order: int
    run: Callable[..., BaseModel]
    owner: str


@dataclass(frozen=True, slots=True)
class ContinueGuard:
    """`guard(state, ctx) -> reason | None`: a reason refuses continue (`cannot_continue`)."""

    order: int
    guard: Callable[..., str | None]
    owner: str


@dataclass(frozen=True, slots=True)
class SelectionProposer:
    """`propose(state, ctx, month) -> [Candidate]` of one kind; it never draws (AD-8)."""

    kind: str
    order: int
    propose: Propose
    owner: str


@dataclass(frozen=True, slots=True)
class UpcomingCostProvider:
    """`provide(state, ctx) -> [UpcomingCost]`: what the open phase of M + 1 will charge,
    from the stored state of M (FR-57, Story 9.4). It never draws and never writes."""

    order: int
    provide: Callable[..., Sequence[Upcoming]]
    owner: str


@dataclass(frozen=True, slots=True)
class CrisisOptionProvider:
    """`provide(state, ctx) -> [CrisisOption]`: the crisis options its slice owns (FR-32b,
    Story 7.7), each possible or not, with the month it lands. It never draws or writes."""

    order: int
    provide: CrisisOptions
    owner: str


@dataclass(frozen=True, slots=True)
class AfterActionHook:
    """`after_action(state, action, ctx) -> state`, run by `pipeline.apply()` after every
    slice action handler that succeeded (Story 7.7), never after the start, continue or end
    early, and never after a refusal. It writes only its owner's section and the kernel's
    open ones, checked like a handler."""

    order: int
    after_action: Callable[..., BaseModel]
    owner: str


@dataclass(frozen=True, slots=True)
class ViewPart:
    name: str
    model: type[BaseModel]
    build: Callable[..., BaseModel | None]
    owner: str


@dataclass(frozen=True, slots=True)
class ViewRow:
    """A row in a shared surface (AD-21): `build(vctx) -> row | None` in `row_slot`."""

    row_slot: str
    order: int
    build: Callable[..., BaseModel | None]
    owner: str


@dataclass(frozen=True, slots=True)
class EffectHandler:
    """The one handler of an option effect kind (AD-21, Story 2.5).

    - `param_model`: the kind's params, a subclass of `EffectParams`; the loader and the
      content check type every effect of this kind with it.
    - `possible(state, params, ctx) -> bool`: whether the effect can happen on the state
      before the option. `ctx` is a `KernelContext`, or the `ViewContext` when the view
      marks a locked option; it never draws.
    - `apply(state, params, cause, ctx) -> state`: the effect under the choice's cause.
      It writes only its owner's section and the kernel's open ones (ledger, results).
    """

    kind: str
    owner: str
    param_model: type[EffectParams]
    possible: Callable[..., bool]
    apply: Callable[..., BaseModel]


@dataclass(frozen=True, slots=True)
class DeletedUser:
    """What an on-account-deleted hook learns about the user just deleted (AD-15).

    `is_test` is `users.is_test`. `playtest_records` is the PLAYTEST_RECORDS switch, set
    by `delete_account` from settings, because the kernel is built without settings
    (Story 10.1). A hook decides for itself whether it removed anything.
    """

    user_id: UUID
    normalized_email: str
    is_test: bool
    playtest_records: bool


@dataclass(frozen=True, slots=True)
class GameUser:
    """What an on-action hook learns about the player (AD-15, Story 10.1): the account,
    when it was created and whether it is a test account. Never the email or nickname."""

    user_id: UUID
    created_at: datetime
    is_test: bool


# `hook(session, deleted)`, in `delete_account`'s transaction, after the user row is gone.
OnAccountDeleted = Callable[[Any, DeletedUser], Awaitable[None]]
# `on_action(session, user, before, after, action, now, kernel)`: after the engine step of
# every applied action, in the pipeline's transaction, while PLAYTEST_RECORDS is on.
# `before` is the state before the action, None for a start with no playthrough before;
# `after` is the state the pipeline stores. `kernel` lets the hook read `merged_facts`.
OnAction = Callable[
    [Any, GameUser, BaseModel | None, BaseModel, BaseModel, datetime, "Kernel"], Awaitable[None]
]
# `lock(session, user_id)`: an extra row lock, taken right after the playthrough lock.
ExtraLock = Callable[[Any, UUID], Awaitable[None]]
# `run(session, now, kernel, settings)`: one daily job (AD-21 «CLI, jobs, seeds»).
DailyJobRun = Callable[[Any, datetime, "Kernel", Any], Awaitable[None]]
# `guard(session, normalized_email)` -> an `AppError` refusal, or None to let it through.
SignUpGuard = Callable[[Any, str], Awaitable[Exception | None]]
# `configure(parser)` adds the command's arguments to its argparse subparser.
CliConfigure = Callable[[Any], None]
# `run(args, settings)` -> the process exit code.
CliRun = Callable[[Any, Any], int]


@dataclass(frozen=True, slots=True)
class OnAccountDeletedEntry:
    """A shell hook `delete_account` runs after it deletes the user row (AD-15, Story 1.7)."""

    order: int
    owner: str
    hook: OnAccountDeleted


@dataclass(frozen=True, slots=True)
class OnActionEntry:
    """A shell hook the pipeline runs after the engine step (AD-15, Story 10.1)."""

    order: int
    owner: str
    hook: OnAction


@dataclass(frozen=True, slots=True)
class ExtraLockEntry:
    """A row lock the pipeline takes after the playthrough lock, or after the sessions lock
    when the user has no playthrough (AD-4, AD-15, Story 10.1)."""

    order: int
    owner: str
    lock: ExtraLock


@dataclass(frozen=True, slots=True)
class DailyJob:
    """A job the daily runner runs once a day, in `order` (AD-21, Story 1.7)."""

    name: str
    order: int
    owner: str
    run: DailyJobRun


@dataclass(frozen=True, slots=True)
class SignUpGuardEntry:
    """A shell hook sign-up runs before the email-in-use check (AD-15, Story 1.8)."""

    order: int
    owner: str
    guard: SignUpGuard


@dataclass(frozen=True, slots=True)
class CliCommand:
    """A `python -m app.cli <name> ...` command a slice brings (AD-21 «CLI, jobs, seeds»)."""

    name: str
    help: str
    owner: str
    configure: CliConfigure
    run: CliRun


# `rule(view) -> action | None`: the next action for a player view, as the action log
# stores it (`request_id`, `playthrough_id`, `month` and `plan_version` are filled by the
# seed CLI), or None to stop. `PlayerView` is composed at `build()`, so it takes a
# `BaseModel`.
SeedRule = Callable[[BaseModel], dict[str, Any] | None]


@dataclass(frozen=True, slots=True)
class SeedScenario:
    """A seeded test user (Story 2.9, AD-21 «CLI, jobs, seeds»).

    - `name`: the user's name, `<name>@lifemode.test`; unique across the kernel.
    - `seed`: the playthrough's seed, pinned by the start override (AD-4).
    - `library_version`: the library the start pins, with the config its manifest names;
      None for the newest play library.
    - `actions`: stored choices, played in order (a CI user, on `library/test-v1`), or
      empty when `rule` plays instead.
    - `rule`: a pure function of the player view, played on the newest library (an
      examiner user); None for a CI user.
    - `targets`: facts the user's state must equal after the run (CI users).
    - `ranges`: facts the user's state must fall in after the run, as `(low, high)` with
      None for an open end (examiner users).
    - `nickname`: the user's nickname.
    """

    name: str
    seed: int
    library_version: str | None = None
    actions: tuple[dict[str, Any], ...] = ()
    rule: SeedRule | None = None
    targets: Mapping[str, object] = MappingProxyType({})
    ranges: Mapping[str, tuple[int | None, int | None]] = MappingProxyType({})
    nickname: str = "Mak"
    owner: str = ""

    @property
    def is_ci(self) -> bool:
        """A CI user plays stored choices on test content; an examiner user a rule."""
        return self.rule is None

    @property
    def starts_a_life(self) -> bool:
        return bool(self.actions) or self.rule is not None


@dataclass(frozen=True, slots=True)
class Kernel:
    """Every registration, frozen. Built once per process by `registry.build_kernel()`."""

    slices: tuple[str, ...]
    sections: tuple[SectionRegistration, ...]
    actions: tuple[ActionRegistration, ...]
    start_hooks: tuple[StartHook, ...]
    facts: tuple[FactProvider, ...]
    view_parts: tuple[ViewPart, ...]
    state_type: type[BaseModel]
    # The one action union (AD-4), members sorted by `type`.
    action_type: Any
    game_request_type: type[BaseModel]
    player_view_type: type[BaseModel]
    # Sorted by `order`; `delete_account` runs them in this order.
    on_account_deleted: tuple[OnAccountDeletedEntry, ...] = ()
    # Sorted by `order`; the daily runner runs them in this order.
    daily_jobs: tuple[DailyJob, ...] = ()
    # Sorted by `order`; sign-up runs them in this order while PLAYTEST_RECORDS is on.
    sign_up_guards: tuple[SignUpGuardEntry, ...] = ()
    # Sorted by `order`; the pipeline runs them in this order while PLAYTEST_RECORDS is on.
    on_action: tuple[OnActionEntry, ...] = ()
    # Sorted by `order`; the pipeline takes them in this order while PLAYTEST_RECORDS is on.
    extra_locks: tuple[ExtraLockEntry, ...] = ()
    cli_commands: tuple[CliCommand, ...] = ()
    # Sorted by `kind`; one handler per kind (AD-21).
    effect_handlers: tuple[EffectHandler, ...] = ()
    # Sorted by the slot's place in `MONTH_STEPS`, then by `order`.
    month_steps: tuple[MonthStep, ...] = ()
    # Sorted by `order`; continue runs them in this order.
    continue_guards: tuple[ContinueGuard, ...] = ()
    # Sorted by kind, then `order`.
    selection_proposers: tuple[SelectionProposer, ...] = ()
    # Sorted by `order`; `pipeline.upcoming_costs` runs them in this order (Story 9.4).
    upcoming_providers: tuple[UpcomingCostProvider, ...] = ()
    # Sorted by `order`; `credit`'s crisis step collects them in this order (Story 7.7).
    crisis_option_providers: tuple[CrisisOptionProvider, ...] = ()
    # Sorted by `order`; `pipeline.apply()` runs them in this order (Story 7.7).
    after_action_hooks: tuple[AfterActionHook, ...] = ()
    # Sorted by the slot's place in `ROW_SLOTS`, then by `order`.
    rows: tuple[ViewRow, ...] = ()
    # In registration order; the seed CLI makes them in this order.
    seed_scenarios: tuple[SeedScenario, ...] = ()

    @property
    def action_tags(self) -> frozenset[str]:
        return frozenset(action.type for action in self.actions)

    @property
    def effect_table(self) -> Mapping[str, EffectHandler]:
        """Each effect kind's handler, the table the loader and the steps read."""
        return MappingProxyType({h.kind: h for h in self.effect_handlers})

    @property
    def section_owners(self) -> Mapping[str, str]:
        """Each state section's owner, for the section checks (AD-21)."""
        return MappingProxyType({s.name: s.owner for s in self.sections})

    @property
    def effects(self) -> EffectTable:
        """What a step or the view needs to run or judge an option's effects."""
        return EffectTable(handlers=self.effect_table, section_owners=self.section_owners)

    def section_owner(self, name: str) -> str:
        return next(s.owner for s in self.sections if s.name == name)

    def slot_steps(self, slot: str) -> tuple[MonthStep, ...]:
        """The handlers of month-step slot `slot`, in order."""
        return tuple(step for step in self.month_steps if step.slot == slot)

    def slot_rows(self, row_slot: str) -> tuple[ViewRow, ...]:
        """The rows of view-row slot `row_slot`, in order."""
        return tuple(row for row in self.rows if row.row_slot == row_slot)

    def build_rows(self, vctx: Any) -> dict[str, list[BaseModel]]:
        """Every view-row slot's rows for `vctx`, in order, the ones that built None left
        out: the one place `view()` builds rows. Each is its slot's model (`build()`)."""
        built: dict[str, list[BaseModel]] = {}
        for row_slot in ROW_SLOTS:
            rows = (row.build(vctx) for row in self.slot_rows(row_slot))
            built[row_slot] = [row for row in rows if row is not None]
        return built

    def proposers(self, kind: str) -> tuple[Propose, ...]:
        """The selection proposers of `kind`, in order."""
        return tuple(p.propose for p in self.selection_proposers if p.kind == kind)

    @property
    def next_month_actions(self) -> tuple[str, ...]:
        """The action types whose effect starts next month (FR-49), sorted."""
        return tuple(a.type for a in self.actions if a.starts_next_month)

    @property
    def last_month_no_effect_actions(self) -> tuple[str, ...]:
        """What month 60 lists as having no effect (FR-49, #505), sorted: the actions whose
        effect starts next month, except those the handler refuses in month 60."""
        return tuple(
            a.type for a in self.actions if a.starts_next_month and not a.refused_in_last_month
        )

    def order_lines(self) -> list[str]:
        """The golden listing: every registration with its order and owner."""
        lines = [f"slice {name}" for name in self.slices]
        lines += [f"section {s.name} order={s.order} owner={s.owner}" for s in self.sections]
        lines += [
            f"action {a.type} owner={a.owner}"
            + (" starts_next_month" if a.starts_next_month else "")
            + (" plan_action" if a.plan_action else "")
            + (" refused_in_last_month" if a.refused_in_last_month else "")
            + (f" {_qualname(a.handler)}" if a.handler is not None else "")
            for a in self.actions
        ]
        lines += [
            f"start_hook order={h.order} owner={h.owner} {_qualname(h.on_start)}"
            for h in self.start_hooks
        ]
        lines += [f"fact {f.name} order={f.order} owner={f.owner}" for f in self.facts]
        lines += [f"view_part {p.name} owner={p.owner} {p.model.__name__}" for p in self.view_parts]
        lines += [
            f"on_account_deleted order={e.order} owner={e.owner} {_qualname(e.hook)}"
            for e in self.on_account_deleted
        ]
        lines += [
            f"daily_job {j.name} order={j.order} owner={j.owner} {_qualname(j.run)}"
            for j in self.daily_jobs
        ]
        lines += [
            f"sign_up_guard order={g.order} owner={g.owner} {_qualname(g.guard)}"
            for g in self.sign_up_guards
        ]
        lines += [
            f"on_action order={e.order} owner={e.owner} {_qualname(e.hook)}" for e in self.on_action
        ]
        lines += [
            f"extra_lock order={e.order} owner={e.owner} {_qualname(e.lock)}"
            for e in self.extra_locks
        ]
        lines += [f"cli_command {c.name} owner={c.owner}" for c in self.cli_commands]
        lines += [
            f"effect_handler {h.kind} owner={h.owner} {h.param_model.__name__}"
            for h in self.effect_handlers
        ]
        for phase, kind, name in MONTH_STEPS:
            lines.append(f"month {phase} {kind} {name}")
            lines += [
                f"month_step {s.slot} order={s.order} owner={s.owner} {_qualname(s.run)}"
                for s in self.slot_steps(name)
            ]
        lines += [
            f"continue_guard order={g.order} owner={g.owner} {_qualname(g.guard)}"
            for g in self.continue_guards
        ]
        lines += [
            f"crisis_options order={c.order} owner={c.owner} {_qualname(c.provide)}"
            for c in self.crisis_option_providers
        ]
        lines += [
            f"after_action order={h.order} owner={h.owner} {_qualname(h.after_action)}"
            for h in self.after_action_hooks
        ]
        lines += [
            f"selection_proposer {p.kind} order={p.order} owner={p.owner} {_qualname(p.propose)}"
            for p in self.selection_proposers
        ]
        lines += [
            f"upcoming_costs order={u.order} owner={u.owner} {_qualname(u.provide)}"
            for u in self.upcoming_providers
        ]
        for row_slot, row_model in ROW_SLOTS.items():
            lines.append(f"row_slot {row_slot} {row_model.__name__}")
            lines += [
                f"row {r.row_slot} order={r.order} owner={r.owner} {_qualname(r.build)}"
                for r in self.slot_rows(row_slot)
            ]
        lines += [f"seed_scenario {s.name} owner={s.owner}" for s in self.seed_scenarios]
        return lines


def _check_row_type(row: ViewRow) -> None:
    """A row's `build` must declare that it returns its slot's model or None."""
    model = ROW_SLOTS[row.row_slot]
    try:
        returned = get_type_hints(row.build).get("return")
    except (NameError, TypeError):
        # An unresolvable annotation, or a callable with none (a `functools.partial`).
        returned = None
    if set(get_args(returned)) != {model, type(None)}:
        raise KernelError(
            f"a {row.row_slot!r} row of {row.owner!r} must return {model.__name__} | None, "
            f"not {returned!r}"
        )


def _qualname(fn: Callable[..., Any]) -> str:
    return f"{fn.__module__}.{fn.__qualname__}"


def check_owned_sections(
    owners: Mapping[str, str],
    before: BaseModel,
    after: BaseModel,
    owner: str,
    *,
    also: frozenset[str] = frozenset(),
) -> None:
    """Raise if a callable of `owner` changed a section that is neither its own (or one
    owned by a slice in `also`) nor one of the kernel's open sections; `core` and other
    slices' sections are closed (AD-21)."""
    for name, section_owner in owners.items():
        if section_owner == owner or section_owner in also:
            continue
        if section_owner == KERNEL and name != CORE:
            continue
        if getattr(before, name) != getattr(after, name):
            raise KernelError(
                f"a handler of {owner!r} changed the section {name!r} owned by {section_owner!r}"
            )


def _unique_orders(point: str, orders: list[int]) -> None:
    seen: set[int] = set()
    for order in orders:
        if order in seen:
            raise KernelError(f"two {point} registrations have order {order}")
        seen.add(order)


class KernelBuilder:
    def __init__(self) -> None:
        self._slices: list[str] = []
        self._owner = KERNEL
        self._on_account_deleted: list[OnAccountDeletedEntry] = []
        self._daily_jobs: list[DailyJob] = []
        self._sign_up_guards: list[SignUpGuardEntry] = []
        self._on_action: list[OnActionEntry] = []
        self._extra_locks: list[ExtraLockEntry] = []
        self._cli_commands: list[CliCommand] = []
        self._effect_handlers: list[EffectHandler] = []
        self._month_steps: list[MonthStep] = []
        self._continue_guards: list[ContinueGuard] = []
        self._selection_proposers: list[SelectionProposer] = []
        self._upcoming_providers: list[UpcomingCostProvider] = []
        self._crisis_option_providers: list[CrisisOptionProvider] = []
        self._after_action_hooks: list[AfterActionHook] = []
        self._rows: list[ViewRow] = []
        self._seed_scenarios: list[SeedScenario] = []
        self._built = False
        self._sections: list[SectionRegistration] = []
        self._actions: list[ActionRegistration] = []
        self._start_hooks: list[StartHook] = []
        self._facts: list[FactProvider] = []
        self._view_parts: list[ViewPart] = []
        # The kernel's own registrations.
        self.add_state_section(CORE, GameCore, CORE_SECTION_ORDER)
        for name, model, order in KERNEL_SECTIONS:
            self.add_state_section(name, model, order)
        self.add_action(StartAction, starts_next_month=False)
        self.add_action(ContinueAction, starts_next_month=False)
        self.add_action(EndEarlyAction, starts_next_month=False)

    def add_slice(self, name: str) -> None:
        """Record that a slice is wired in. Called by the registry before `contribute`;
        the registrations that follow are owned by it."""
        self._check_open()
        if name in self._slices:
            raise KernelError(f"slice {name!r} registered twice")
        self._slices.append(name)
        self._owner = name

    def add_state_section(self, name: str, model: type[BaseModel], order: int) -> None:
        """A section of the state document. Every field of a slice's model has a default."""
        self._check_open()
        if any(s.name == name for s in self._sections):
            raise KernelError(f"state section {name!r} registered twice")
        if self._owner != KERNEL:
            for field_name, info in model.model_fields.items():
                if info.is_required():
                    raise KernelError(f"section {name!r}: field {field_name!r} has no default")
        self._sections.append(SectionRegistration(name, model, order, self._owner))

    def add_action(
        self,
        model: type[BaseModel],
        handler: Callable[..., BaseModel] | None = None,
        *,
        starts_next_month: bool,
        plan_action: bool = False,
        refused_in_last_month: bool = False,
    ) -> None:
        """An action member of the one union (AD-4); its `type` is a one-value Literal.

        A slice's member needs `handler(state, action, ctx) -> state`; the kernel's own
        members (the start, continue, end early) keep their built-in handling in the pipeline. Every
        member says whether its effect starts next month (FR-49): in month 60 the view
        lists those as having no effect. A plan action (Story 6.1) changes the month plan:
        its model carries `plan_version: int`, which the pipeline checks and raises. A
        member whose handler refuses it in month 60 because of the month alone says so
        (`refused_in_last_month`, #505), and the month-60 list leaves it out: the flag
        declares the handler's refusal, which the kernel can't see without running it.
        """
        self._check_open()
        annotation = model.model_fields["type"].annotation
        (tag,) = get_args(annotation)
        if any(a.type == tag for a in self._actions):
            raise KernelError(f"action type {tag!r} registered twice")
        if self._owner != KERNEL and handler is None:
            raise KernelError(f"action {tag!r} needs a handler")
        if plan_action:
            field = model.model_fields.get("plan_version")
            if field is None or field.annotation is not int:
                raise KernelError(f"plan action {tag!r} needs a field plan_version: int")
        self._actions.append(
            ActionRegistration(
                tag,
                model,
                self._owner,
                handler,
                starts_next_month,
                plan_action,
                refused_in_last_month,
            )
        )

    def add_start_hook(self, order: int, on_start: Callable[..., BaseModel]) -> None:
        """`on_start(state, start_action, ctx) -> state`, writing only its own section."""
        self._check_open()
        self._start_hooks.append(StartHook(order, on_start, self._owner))

    def add_fact(self, name: str, order: int, provide: Callable[[BaseModel], object]) -> None:
        """The one provider of a fact declared in `shared/engine/facts.py` (AD-16)."""
        self._check_open()
        if name not in FACTS:
            raise KernelError(f"fact {name!r} isn't declared in shared/engine/facts.py")
        if any(f.name == name for f in self._facts):
            raise KernelError(f"fact {name!r} has two providers")
        self._facts.append(FactProvider(name, order, provide, self._owner))

    def add_view_part(
        self, name: str, model: type[BaseModel], build: Callable[..., BaseModel | None]
    ) -> None:
        """`build(vctx) -> model | None`, one field of `PlayerView` (AD-13)."""
        self._check_open()
        if name in ViewBase.model_fields or any(p.name == name for p in self._view_parts):
            raise KernelError(f"view part {name!r} registered twice")
        self._view_parts.append(ViewPart(name, model, build, self._owner))

    def add_row(self, row_slot: str, order: int, build: Callable[..., BaseModel | None]) -> None:
        """`build(vctx) -> row | None` in view-row slot `row_slot` (AD-21). An unknown slot
        or a repeated `order` in a slot is refused at `build()`."""
        self._check_open()
        self._rows.append(ViewRow(row_slot, order, build, self._slice_owner()))

    def add_on_account_deleted(self, order: int, hook: OnAccountDeleted) -> None:
        """Register an on-account-deleted hook (AD-15). A duplicate `order` is refused at
        `build()`."""
        self._check_open()
        self._on_account_deleted.append(
            OnAccountDeletedEntry(order=order, owner=self._slice_owner(), hook=hook)
        )

    def add_daily_job(self, name: str, order: int, run: DailyJobRun) -> None:
        """Register a daily job. A duplicate `name` or `order` is refused at `build()`."""
        self._check_open()
        self._daily_jobs.append(
            DailyJob(name=name, order=order, owner=self._slice_owner(), run=run)
        )

    def add_sign_up_guard(self, order: int, guard: SignUpGuard) -> None:
        """Register a sign-up guard (AD-15). A duplicate `order` is refused at `build()`."""
        self._check_open()
        self._sign_up_guards.append(
            SignUpGuardEntry(order=order, owner=self._slice_owner(), guard=guard)
        )

    def add_on_action(self, order: int, hook: OnAction) -> None:
        """Register an on-action hook (AD-15). A duplicate `order` is refused at `build()`."""
        self._check_open()
        self._on_action.append(OnActionEntry(order=order, owner=self._slice_owner(), hook=hook))

    def add_lock(self, order: int, lock: ExtraLock) -> None:
        """Register an extra lock (AD-4, AD-15). A duplicate `order` is refused at
        `build()`."""
        self._check_open()
        self._extra_locks.append(ExtraLockEntry(order=order, owner=self._slice_owner(), lock=lock))

    def add_cli_command(self, name: str, help: str, configure: CliConfigure, run: CliRun) -> None:
        """Register a CLI command. A duplicate `name` is refused at `build()`."""
        self._check_open()
        self._cli_commands.append(
            CliCommand(
                name=name, help=help, owner=self._slice_owner(), configure=configure, run=run
            )
        )

    def add_effect_handler(
        self,
        kind: str,
        param_model: type[EffectParams],
        possible: Callable[..., bool],
        apply: Callable[..., BaseModel],
    ) -> None:
        """The handler of option effect kind `kind` (AD-21). A second handler for a kind
        is refused at `build()`; `lists.yaml` names the slice that must own it."""
        self._check_open()
        owner = self._slice_owner()
        if not _KIND.match(kind):
            raise KernelError(f"effect kind {kind!r} isn't a name (a-z, 0-9, _)")
        if not (isinstance(param_model, type) and issubclass(param_model, EffectParams)):
            raise KernelError(f"effect kind {kind!r}: its params must subclass EffectParams")
        self._effect_handlers.append(EffectHandler(kind, owner, param_model, possible, apply))

    def add_month_step(self, slot: str, order: int, run: Callable[..., BaseModel]) -> None:
        """`run(state, ctx, month) -> state` in month-step slot `slot` (AD-21). An unknown
        slot or a repeated `order` in a slot is refused at `build()`."""
        self._check_open()
        self._month_steps.append(MonthStep(slot, order, run, self._slice_owner()))

    def add_continue_guard(self, order: int, guard: Callable[..., str | None]) -> None:
        """`guard(state, ctx) -> reason | None`, run in order by continue (AD-21)."""
        self._check_open()
        self._continue_guards.append(ContinueGuard(order, guard, self._slice_owner()))

    def add_selection_proposer(self, kind: str, order: int, propose: Propose) -> None:
        """`propose(state, ctx, month) -> [Candidate]` for the selection step (AD-8). An
        unknown kind or a repeated `order` within a kind is refused at `build()`."""
        self._check_open()
        self._selection_proposers.append(
            SelectionProposer(kind, order, propose, self._slice_owner())
        )

    def add_upcoming_costs(self, order: int, provide: Callable[..., Sequence[Upcoming]]) -> None:
        """`provide(state, ctx) -> [UpcomingCost]`, next month's known costs (FR-57, Story
        9.4). A repeated `order` is refused at `build()`."""
        self._check_open()
        self._upcoming_providers.append(UpcomingCostProvider(order, provide, self._slice_owner()))

    def add_crisis_options(self, order: int, provide: CrisisOptions) -> None:
        """`provide(state, ctx) -> [CrisisOption]`, the crisis options its slice owns (FR-32b,
        Story 7.7). A repeated `order` is refused at `build()`."""
        self._check_open()
        self._crisis_option_providers.append(
            CrisisOptionProvider(order, provide, self._slice_owner())
        )

    def add_after_action(self, order: int, hook: Callable[..., BaseModel]) -> None:
        """`hook(state, action, ctx) -> state`, run after every slice action that succeeded
        (Story 7.7). A repeated `order` is refused at `build()`."""
        self._check_open()
        self._after_action_hooks.append(AfterActionHook(order, hook, self._slice_owner()))

    def add_seed_scenario(self, scenario: SeedScenario) -> None:
        """A seeded test user (Story 2.9). It has stored actions or a rule, never both
        (neither: a user with no life); a duplicate name is refused at `build()`."""
        self._check_open()
        if scenario.actions and scenario.rule is not None:
            raise KernelError(f"seed scenario {scenario.name!r} has both actions and a rule")
        self._seed_scenarios.append(replace(scenario, owner=self._slice_owner()))

    def build(self) -> Kernel:
        self._check_open()
        _unique_orders("state section", [s.order for s in self._sections])
        _unique_orders("start hook", [h.order for h in self._start_hooks])
        _unique_orders("fact", [f.order for f in self._facts])
        _unique_orders("on_account_deleted", [e.order for e in self._on_account_deleted])
        _unique_orders("daily job", [job.order for job in self._daily_jobs])
        job_names = [job.name for job in self._daily_jobs]
        if len(set(job_names)) != len(job_names):
            raise KernelError(f"daily job names repeat: {sorted(job_names)}")
        _unique_orders("sign_up_guard", [g.order for g in self._sign_up_guards])
        _unique_orders("on_action", [e.order for e in self._on_action])
        _unique_orders("extra lock", [e.order for e in self._extra_locks])
        command_names = [command.name for command in self._cli_commands]
        if len(set(command_names)) != len(command_names):
            raise KernelError(f"cli command names repeat: {sorted(command_names)}")
        kinds = [handler.kind for handler in self._effect_handlers]
        for kind in kinds:
            if kinds.count(kind) > 1:
                raise KernelError(f"effect kind {kind!r} has two handlers")
        for step in self._month_steps:
            if step.slot not in MONTH_SLOTS:
                raise KernelError(f"month-step slot {step.slot!r} isn't one the kernel defines")
        for slot in MONTH_SLOTS:
            orders = [step.order for step in self._month_steps if step.slot == slot]
            _unique_orders(f"month-step slot {slot!r}", orders)
        _unique_orders("continue guard", [g.order for g in self._continue_guards])
        for proposer in self._selection_proposers:
            if proposer.kind not in PROPOSER_KINDS:
                raise KernelError(f"selection proposer kind {proposer.kind!r} isn't known")
        for kind in PROPOSER_KINDS:
            orders = [p.order for p in self._selection_proposers if p.kind == kind]
            _unique_orders(f"selection proposer {kind!r}", orders)
        _unique_orders("upcoming costs", [u.order for u in self._upcoming_providers])
        _unique_orders("crisis options", [c.order for c in self._crisis_option_providers])
        _unique_orders("after action", [h.order for h in self._after_action_hooks])
        for row in self._rows:
            if row.row_slot not in ROW_SLOTS:
                raise KernelError(f"view-row slot {row.row_slot!r} isn't one the kernel defines")
            _check_row_type(row)
        for row_slot in ROW_SLOTS:
            orders = [row.order for row in self._rows if row.row_slot == row_slot]
            _unique_orders(f"view-row slot {row_slot!r}", orders)
        scenario_names = [scenario.name for scenario in self._seed_scenarios]
        if len(set(scenario_names)) != len(scenario_names):
            raise KernelError(f"seed scenario names repeat: {sorted(scenario_names)}")
        self._built = True
        sections = tuple(sorted(self._sections, key=lambda s: s.order))
        actions = tuple(sorted(self._actions, key=lambda a: a.type))
        view_parts = tuple(sorted(self._view_parts, key=lambda p: p.name))
        action_type = _action_union(actions)
        return Kernel(
            slices=tuple(self._slices),
            sections=sections,
            actions=actions,
            start_hooks=tuple(sorted(self._start_hooks, key=lambda h: h.order)),
            facts=tuple(sorted(self._facts, key=lambda f: f.order)),
            view_parts=view_parts,
            state_type=_state_model(sections),
            action_type=action_type,
            game_request_type=_request_model(action_type),
            player_view_type=_view_model(view_parts),
            on_account_deleted=tuple(sorted(self._on_account_deleted, key=lambda e: e.order)),
            daily_jobs=tuple(sorted(self._daily_jobs, key=lambda job: job.order)),
            sign_up_guards=tuple(sorted(self._sign_up_guards, key=lambda g: g.order)),
            on_action=tuple(sorted(self._on_action, key=lambda e: e.order)),
            extra_locks=tuple(sorted(self._extra_locks, key=lambda e: e.order)),
            cli_commands=tuple(self._cli_commands),
            effect_handlers=tuple(sorted(self._effect_handlers, key=lambda h: h.kind)),
            month_steps=tuple(
                sorted(self._month_steps, key=lambda m: (MONTH_SLOTS.index(m.slot), m.order))
            ),
            continue_guards=tuple(sorted(self._continue_guards, key=lambda g: g.order)),
            selection_proposers=tuple(
                sorted(self._selection_proposers, key=lambda p: (p.kind, p.order))
            ),
            upcoming_providers=tuple(sorted(self._upcoming_providers, key=lambda u: u.order)),
            crisis_option_providers=tuple(
                sorted(self._crisis_option_providers, key=lambda c: c.order)
            ),
            after_action_hooks=tuple(sorted(self._after_action_hooks, key=lambda h: h.order)),
            rows=tuple(sorted(self._rows, key=lambda r: (_ROW_SLOT_PLACES[r.row_slot], r.order))),
            seed_scenarios=tuple(self._seed_scenarios),
        )

    def _slice_owner(self) -> str:
        """The owner of a shell registration: always a slice, never the kernel."""
        if self._owner == KERNEL:
            raise KernelError("register from a slice's contribute, after add_slice")
        return self._owner

    def _check_open(self) -> None:
        if self._built:
            raise KernelError("the kernel is already built")


def _state_model(sections: tuple[SectionRegistration, ...]) -> type[BaseModel]:
    """`core` is required; every other section defaults, so `new_state` validates `{core}`."""
    fields: dict[str, Any] = {}
    for s in sections:
        if s.name == CORE:
            fields[s.name] = (s.model, ...)
        else:
            fields[s.name] = (s.model, Field(default_factory=s.model))
    return create_model("GameState", __config__=ConfigDict(frozen=True), **fields)


def _action_union(actions: tuple[ActionRegistration, ...]) -> Any:
    members = tuple(a.model for a in actions)
    return Annotated[Union[members], Field(discriminator="type")]  # noqa: UP007


def _request_model(action_type: Any) -> type[BaseModel]:
    """`{request_id, playthrough_id, month, action}`, strict, unknown fields ignored."""
    return create_model(
        "GameRequest",
        __config__=ConfigDict(strict=True, frozen=True, extra="ignore"),
        request_id=(UUID, ...),
        playthrough_id=(UUID | None, ...),
        month=(int, ...),
        action=(action_type, ...),
    )


def _view_model(parts: tuple[ViewPart, ...]) -> type[BaseModel]:
    fields: dict[str, Any] = {p.name: (p.model | None, ...) for p in parts}
    return create_model("PlayerView", __base__=ViewBase, **fields)
