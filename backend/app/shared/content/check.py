"""The one item check (AD-7): schema, fixed-list names, references, year and month names.

`check_item(kind, raw, ctx)` checks a single item against a loaded library and
returns the item, or None, with every error it found. The loader and the content
check both call it, and nothing else repeats these checks. In V2 the same function
checks a generated item before a player sees it.

An event is a regular event or the fixed pengegave event, told apart by `type`. The
pengegave's check needs the library's config: every possible gift amount must show
2-4 options, and every shown purchase must be affordable and cost a cited figure.
`gift_count_errors` is the one library-level rule: exactly one gift event.

A regular event's option effects are checked against the kernel's effect table (AD-21,
Story 2.5): the kind is in `lists.yaml`, the kernel has its handler, and the params
validate against the handler's `ParamModel`. The checked event holds the typed params.
`lists.yaml` itself fails when a listed kind has no handler, or its handler belongs to
another slice than the one listed. With an empty table every effect fails, so a caller
that forgets the kernel can't let an effect through. Story 4.5: every mechanism `lists.yaml`
lists is one of the ten the ending's tips are written for (`MECHANISMS`). Story 8.2: an
effect's `changed_flag()` must be a listed content flag, never a derived one (AD-16), and
each flag its `derived_flags_changed()` names, in an event's or an open option's effects,
must be a derived flag in `lists.yaml`.

A room state (Story 8.1) names a layer from `room_layers` and flags from `lists.yaml`, and
its texts are shown as written, so they hold no placeholder. `room_errors` is the
library-level rule (PRD addendum «Room state schema»): for every combination of the flags
a layer's states name, exactly one of its states matches. The kinds whose texts are shown
as written (room, expense, activity, open option) name each placeholder once, in their own
rule (#289).

A message (Story 5.1) names a sender from `lists.yaml`. Its text uses `{nickname}`,
`{month}` and only what its arrival stores (Story 5.2: `{amount}` for the two bank
arrivals), and a drawn message's flags are listed. An offer message (Story 5.3) names an
FR-18 row of the library's config that has offer months, and its blocking flags are
listed. `message_errors` is the library-level rule: exactly one message per goal 1
threshold, one savings-interest message, and at most one offer message per option. A drawn
offer (Story 8.4) lists its flags, names a `Rate` figure from 0 to 1 as its chance, and is
the only message of its offer kind.

An open option (Story 5.4) is keyed by its FR-18 option name, has FR-48's rule (the
model's), reads only derived flags (its held flag and its conditions), types its effects
through the kernel's handlers as an event's option does (an effect kind not in
`lists.yaml` is named as such before its handler is looked up, #378), has a row in the
config's FR-18 table, and shows its texts as written. An effect answered by its own action
(`EffectParams.own_action()`, Story 7.4: `family_help`'s `ask_family`) belongs on a regular
event's option only, since `take_option` can't answer it (#419). `option_errors` is the
library-level rule: every offer message's option has an item.

An unexpected expense (Story 3.5) names a kind from `lists.yaml`'s `expense_kinds`, flags
from `lists.yaml`, an `int` figure of the library's config as its amount, and a system
cause from `EXPENSE_CAUSES`; its name is shown as written, so it holds no
placeholder. `expense_errors` is the library-level rule (PRD addendum «Unexpected expense
schema»): a library with expenses has at least one general one (no flags, every age), so
the yearly draw and the fallback always find one. A library with none loads.

An activity (Story 6.1) names a kind from `lists.yaml`'s `activity_kinds`, a mechanism and
flags from `lists.yaml`, and as its price an `int` figure of the library's config above
0 kr (or none, for a free activity); its name and description are shown as written, so
they hold no placeholder. `activity_errors` is the library-level rule (PRD addendum
«Activity schema», FR-53): a library with activities has at least 5 basic ones, at least
2 of them free and general (no flags, ages 15-20), so a player with 0 kr can always plan.
A library with none loads. An activity's price names an `int` figure whose name starts
with `price_` (PR #379), so it can't cite another figure by mistake.

An invitation (Story 6.2) is a drawn, repeatable message (the model's rule) that names an
invitation activity. `invitation_errors` is the library-level rule: its activity exists
and is an invitation activity, the message's age range lies inside the activity's, its
required and blocking flags include the activity's (so it never invites to something the
player can't place), and every invitation activity has an invitation message.

A boomerang pair (Story 5.5, #179) must be reachable on the regular schedule: the opener
has an active month in its age range from which its longest delay lands by the last
active month (`opener_months`), and the follow-up's age range covers every month its
opener can make it due in (each such opener month × each delay, the first active month at
or after: `regular_take_months`). The pushed-out months are only reported
(`check_runner.follow_up_notes`), and so is a follow-up that blocks a flag the option of
its opener that opens it sets (Story 8.11, #386: `check_runner.blocked_follow_up_notes`). The
library gates, the seeded runs and their minimums (`INVITATION_ACTIVITIES_MIN`,
`FOLLOW_UPS_PER_RUN_MIN`) are `check_runner`'s and `app.seeded_runs`'.

Every game text, in every item, falls under the nickname-genitive rule (FR-54): the
nickname placeholder directly followed by «s», «'» or «’» fails, since no ending reads
right for every nickname the rules allow; texts say «du» or «din» instead.

A disclosure (Story 9.3, FR-40) is a text of kind `disclosure`. It is the one game text
exempt from the year and month-name rules, since it names the real dates the figures come
from («satsene for 2026», «fra april til oktober», AD-13); every other rule holds.
`disclosure_group_errors` is the library-level rule: `lists.yaml`'s `disclosure_groups`
list each of `DISCLOSURE_IDS` exactly once, so «Om tallene» shows all 26.
"""

import re
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from itertools import combinations
from types import MappingProxyType
from typing import Any, Literal

from pydantic import BaseModel, TypeAdapter, ValidationError

from app.shared.engine.content_model import (
    CAR_LICENCE_GIFT,
    DISCLOSURE_IDS,
    DRAWN_OFFER_ITEMS,
    EXPENSE_CAUSES,
    GIFT_MAX_SHOWN,
    GIFT_MIN_SHOWN,
    GOAL_THRESHOLDS,
    MECHANISMS,
    NO_LK20,
    REQUIRED_TEXT_KEYS,
    Activity,
    AnyEvent,
    ConfigFigures,
    ConfigManifest,
    CrisisEvent,
    DrawnArrival,
    DrawnOfferArrival,
    EffectParams,
    EffectRef,
    EmployerArrival,
    Event,
    Expense,
    FamilyGiftArrival,
    GiftEvent,
    GoalThresholdArrival,
    LibraryManifest,
    Lists,
    Message,
    OfferArrival,
    OpenOption,
    Option,
    RoomState,
    SavingsInterestArrival,
    SavingsTargetArrival,
    TextItem,
    allowed_placeholders,
    text_marker,
)
from app.shared.engine.follow_ups import first_active_from, is_active, opener_drawable
from app.shared.engine.kernel import EffectHandler
from app.shared.engine.state import LAST_MONTH, age_in_months
from app.shared.engine.unlocks import offered_options

EffectHandlers = Mapping[str, EffectHandler]
NO_HANDLERS: EffectHandlers = MappingProxyType({})

Kind = Literal[
    "config_manifest",
    "figures",
    "library_manifest",
    "lists",
    "event",
    "text",
    "room",
    "message",
    "expense",
    "option",
    "activity",
]

MODELS: dict[Kind, type[BaseModel]] = {
    "config_manifest": ConfigManifest,
    "figures": ConfigFigures,
    "library_manifest": LibraryManifest,
    "lists": Lists,
    "text": TextItem,
    "room": RoomState,
    "message": Message,
    "expense": Expense,
    "option": OpenOption,
    "activity": Activity,
}
# Events are a union told apart by `type`, which `model_validate` can't take.
EVENT_ADAPTER: TypeAdapter[Event | GiftEvent] = TypeAdapter(AnyEvent)
EVENT_TYPES = ("regular", "gift")

# A four-digit year, or a Norwegian month name, in game text (AD-7, AD-13).
YEAR = re.compile(r"\b(19|20)\d{2}\b")
MONTH_NAMES = (
    "januar",
    "februar",
    "mars",
    "april",
    "mai",
    "juni",
    "juli",
    "august",
    "september",
    "oktober",
    "november",
    "desember",
)
MONTH = re.compile(r"\b(" + "|".join(MONTH_NAMES) + r")\b", re.IGNORECASE)
# A typed-in amount in game text (#194, PRD addendum): a number with «kr», «krone(r)» or
# «NOK» on either side («500 kr», «KR 400», «NOK500», «3,50 kr»), also with a scale word
# between («2 millioner kroner», «1,5 mill. kr», «3 tusen kroner»); a number with «,-»
# («500,-»); digits grouped in thousands by a space, a no-break space or a dot
# («100 000», «12.800»); or five or more digits in a row («250000»). A bare number («når du
# fyller 20», «kl. 12.30») is not an amount. «kr» and «krone(r)» match in any case; «NOK»
# in capitals only, since «nok» is a Norwegian word.
_GROUP = r"[ \u00a0\u202f.]"
_NUMBER = rf"(?:\d{{1,3}}(?:{_GROUP}\d{{3}})+|\d+)(?:,\d+)?"
_SCALE = r"(?:\s*(?:millioner|million|milliarder|milliard|mill\.?|mrd\.?|tusen))?"
_KRONER = r"(?:(?i:kroner|krone)\b|(?i:kr)\b\.?|NOK(?![A-Za-z]))"
AMOUNT = re.compile(
    rf"{_NUMBER}{_SCALE}\s*{_KRONER}"
    rf"|(?<!\w){_KRONER}\s*{_NUMBER}"
    rf"|{_NUMBER},-"
    rf"|\b\d{{1,3}}(?:{_GROUP}\d{{3}})+\b"
    r"|\b\d{5,}\b"
)
PLACEHOLDER = re.compile(r"\{([^{}]*)\}")
# The nickname with a genitive ending (FR-54): «{nickname}s», «{nickname}'», «{nickname}’».
GENITIVE = re.compile(r"\{\s*nickname\s*\}([s'’])")


@dataclass(frozen=True)
class CheckContext:
    """What an item is checked against: the library's lists and its other events."""

    lists: Lists | None = None
    # The library's named config, for the amounts its events cite.
    figures: ConfigFigures | None = None
    events: Mapping[str, Event | GiftEvent] = field(default_factory=dict)
    texts: Mapping[str, TextItem] = field(default_factory=dict)
    # The kernel's effect handlers by kind (`Kernel.effect_table`).
    effects: EffectHandlers = NO_HANDLERS


def _location(loc: tuple[int | str, ...]) -> str:
    parts: list[str] = []
    for part in loc:
        if isinstance(part, int):
            parts.append(f"[{part}]")
        else:
            parts.append(f".{part}" if parts else part)
    return "".join(parts) or "(top)"


def _schema_errors(exc: ValidationError, *, union_tags: Sequence[str] = ()) -> list[str]:
    errors = []
    for error in exc.errors(include_url=False):
        message = error["msg"].removeprefix("Value error, ")
        loc = tuple(error["loc"])
        # A union member's tag isn't a field of the file: drop it from the path.
        if loc and loc[0] in union_tags:
            loc = loc[1:]
        errors.append(f"{_location(loc)}: {message}")
    return errors


def parse_item(
    kind: Kind, raw: Any, effects: EffectHandlers | None = None
) -> tuple[BaseModel | None, list[str]]:
    """The schema part only: the item, or None and its schema errors. With `effects`, a
    regular event's effects are typed too (an effect that won't type is an error)."""
    try:
        if kind == "event":
            item = EVENT_ADAPTER.validate_python(raw)
            if effects is not None and isinstance(item, Event):
                typed, errors = typed_effects(item, effects)
                return (None, errors) if errors else (typed, [])
            return item, []
        model = MODELS[kind].model_validate(raw)
        if effects is not None and isinstance(model, OpenOption):
            typed_option, errors = typed_option_effects(model, effects)
            return (None, errors) if errors else (typed_option, [])
        return model, []
    except ValidationError as exc:
        return None, _schema_errors(exc, union_tags=EVENT_TYPES if kind == "event" else ())


def typed_refs(
    refs: Sequence[EffectRef], effects: EffectHandlers, path: str
) -> tuple[list[EffectRef], list[str]]:
    """Every effect's params as its kind's `ParamModel`, or the errors (each under
    `<path>[j]`): a kind with no handler, or params that don't fit the model. An event's
    options and an open option (Story 5.4) type their effects through it."""
    errors: list[str] = []
    typed = []
    for j, ref in enumerate(refs):
        where = f"{path}[{j}]"
        handler = effects.get(ref.kind)
        if handler is None:
            errors.append(f"{where}.kind: {ref.kind!r} has no effect handler in the kernel")
            continue
        if isinstance(ref.params, handler.param_model):
            typed.append(ref)
            continue
        try:
            params = handler.param_model.model_validate(ref.params)
        except ValidationError as exc:
            for error in _schema_errors(exc):
                field, _, message = error.partition(": ")
                errors.append(f"{where}: {message}" if field == "(top)" else f"{where}.{error}")
            continue
        typed.append(ref.model_copy(update={"params": params}))
    return typed, errors


def typed_effects(event: Event, effects: EffectHandlers) -> tuple[Event, list[str]]:
    """The event with every effect's params as its kind's `ParamModel`, or the errors: a
    kind with no handler, or params that don't fit the model."""
    errors: list[str] = []
    options = []
    for i, option in enumerate(event.options):
        refs, found = typed_refs(option.effects, effects, f"options[{i}].effects")
        errors += found
        options.append(option.model_copy(update={"effects": refs}))
    if errors:
        return event, errors
    return event.model_copy(update={"options": options}), []


def typed_option_effects(item: OpenOption, effects: EffectHandlers) -> tuple[OpenOption, list[str]]:
    """The open option with its effects typed, or the errors (Story 5.4)."""
    refs, errors = typed_refs(item.effects, effects, "effects")
    if errors:
        return item, errors
    return item.model_copy(update={"effects": refs}), []


def _effect_kind_errors(event: Event, lists: Lists) -> list[str]:
    listed = {k.kind for k in lists.effect_kinds}
    return [
        f"options[{i}].effects[{j}].kind: {ref.kind!r} isn't an effect kind in lists.yaml"
        for i, option in enumerate(event.options)
        for j, ref in enumerate(option.effects)
        if ref.kind not in listed
    ]


def _option_kind_errors(item: OpenOption, lists: Lists) -> list[str]:
    """An open option's effect kinds are in `lists.yaml` (Story 5.4)."""
    listed = {k.kind for k in lists.effect_kinds}
    return [
        f"effects[{j}].kind: {ref.kind!r} isn't an effect kind in lists.yaml"
        for j, ref in enumerate(item.effects)
        if ref.kind not in listed
    ]


def _effect_rule_errors(event: Event) -> list[str]:
    """The rules that read typed effects: a free option (FR-17), a source for amounts,
    and one effect per exclusive key in an option (so `possible` holds for all)."""
    errors = []
    if not any(option.is_free for option in event.options):
        errors.append("(top): a regular event needs an option with no cost (FR-17)")
    if any(option.has_amount for option in event.options) and not event.source:
        errors.append("(top): an event with amounts needs a source for them")
    for i, option in enumerate(event.options):
        seen: dict[str, int] = {}
        for j, params in enumerate(option.typed_effects or []):
            key = params.exclusive_key()
            if key is None:
                continue
            if key in seen:
                errors.append(
                    f"options[{i}].effects[{j}]: a second effect on {key} "
                    f"(effects[{seen[key]}] has it); an option has one"
                )
            else:
                seen[key] = j
    return errors


def _mechanism_list_errors(lists: Lists) -> list[str]:
    """Each listed mechanism is one of the ten the ending's tips are written for (FR-42)."""
    return [
        f"mechanisms[{index}]: {mechanism!r} isn't one of the ten mechanisms the ending's "
        f"tips are written for"
        for index, mechanism in enumerate(lists.mechanisms)
        if mechanism not in MECHANISMS
    ]


def _effect_kinds_list_errors(lists: Lists, effects: EffectHandlers) -> list[str]:
    """Each listed kind has its handler in the kernel, owned by the listed slice."""
    errors = []
    for index, listed in enumerate(lists.effect_kinds):
        handler = effects.get(listed.kind)
        if handler is None:
            errors.append(
                f"effect_kinds[{index}].kind: {listed.kind!r} has no effect handler in the kernel"
            )
        elif handler.owner != listed.owner:
            errors.append(
                f"effect_kinds[{index}].owner: the handler of {listed.kind!r} belongs to "
                f"{handler.owner!r}, not {listed.owner!r}"
            )
    return errors


def game_texts(model: BaseModel, path: str = "") -> Iterator[tuple[str, str]]:
    """Every game text in the item, with its path. `source` texts are exempt."""
    for name, info in type(model).model_fields.items():
        value = getattr(model, name)
        # An effect's params are written flat in YAML, so its paths skip `params`.
        flat = isinstance(model, EffectRef) and name == "params"
        where = path if flat else f"{path}.{name}" if path else name
        marker = text_marker(info)
        if marker is not None:
            if marker.game and isinstance(value, str):
                yield where, value
            continue
        yield from _nested_texts(value, where)


def _nested_texts(value: Any, path: str) -> Iterator[tuple[str, str]]:
    if isinstance(value, BaseModel):
        yield from game_texts(value, path)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from _nested_texts(item, f"{path}[{index}]")
    elif isinstance(value, dict):
        for key, item in value.items():
            yield from _nested_texts(item, f"{path}.{key}")


def placeholder_name(token: str) -> str:
    """`{month}` or `{month:+3}`: the name before any argument."""
    return token.split(":", 1)[0].strip()


def _text_errors(model: BaseModel, lists: Lists | None, *, as_written: bool = False) -> list[str]:
    """The rules every game text falls under. `as_written`: the kind's texts are shown as
    written and its own rule names every placeholder in them, so an unlisted one isn't
    named a second time here (#289)."""
    listed = set(lists.placeholders) if lists is not None else set()
    # A disclosure names real dates (Story 9.3, AD-13): only the year and month rules skip it.
    dated = isinstance(model, TextItem) and model.kind == "disclosure"
    errors = []
    for where, text in game_texts(model):
        for token in PLACEHOLDER.findall(text):
            if lists is not None and not as_written and placeholder_name(token) not in listed:
                errors.append(f"{where}: the placeholder {{{token}}} isn't in lists.yaml")
        stripped = PLACEHOLDER.sub(
            lambda m: " " if placeholder_name(m.group(1)) in listed else m.group(0), text
        )
        amount = AMOUNT.search(stripped)
        if amount:
            errors.append(
                f"{where}: game text can't write an amount ({amount.group(0).strip()!r}); "
                "the engine writes amounts through a placeholder"
            )
            # «2000 kr» is an amount, not a year: one clear message, not two.
            stripped = AMOUNT.sub(" ", stripped)
        genitive = GENITIVE.search(text)
        if genitive:
            errors.append(
                f"{where}: the nickname can't take a genitive ending "
                f"(«{genitive.group(0)}»); no ending reads right for every nickname, "
                "so write «du» or «din» instead"
            )
        if dated:
            continue
        if YEAR.search(stripped):
            errors.append(
                f"{where}: game text can't write a year (a number 1900-2099 counts as one); "
                "the engine writes years and amounts"
            )
        month = MONTH.search(stripped)
        if month:
            errors.append(
                f"{where}: game text can't name a month ({month.group(0)!r}); "
                "use the month placeholder"
            )
    return errors


def _common_name_errors(event: Event | GiftEvent, lists: Lists) -> list[str]:
    errors = [
        f"mechanisms: {mechanism!r} isn't a mechanism in lists.yaml"
        for mechanism in event.mechanisms
        if mechanism not in lists.mechanisms
    ]
    errors += [
        f"lk20: {code!r} isn't an LK20 code in lists.yaml"
        for code in event.lk20
        if code != NO_LK20 and code not in lists.lk20_codes
    ]
    return errors


def _derived_changed_errors(where: str, params: EffectParams, lists: Lists) -> list[str]:
    """Story 8.2: each flag an effect's `derived_flags_changed()` names is a derived flag
    in `lists.yaml`. The hook is code, not content, so this catches a typo in a handler's
    params as the flag check catches one in content."""
    errors = []
    for flag in sorted(params.derived_flags_changed()):
        if flag not in lists.flag_names:
            errors.append(f"{where}: {flag!r} isn't a flag in lists.yaml")
        elif flag not in lists.derived_flags:
            errors.append(
                f"{where}: {flag!r} isn't a derived flag; derived_flags_changed() names "
                "only the derived flags its handler changes (AD-16)"
            )
    return errors


def _name_errors(event: Event, lists: Lists) -> list[str]:
    errors = []
    flags, derived = lists.flag_names, lists.derived_flags
    for mechanism in event.mechanisms:
        if mechanism not in lists.mechanisms:
            errors.append(f"mechanisms: {mechanism!r} isn't a mechanism in lists.yaml")
    for where, names in (
        ("requires_flags", event.requires_flags),
        ("blocks_flags", event.blocks_flags),
    ):
        for name in names:
            if name not in flags:
                errors.append(f"{where}: {name!r} isn't a flag in lists.yaml")
    for index, option in enumerate(event.options):
        for number, params in enumerate(option.typed_effects or []):
            errors += _derived_changed_errors(
                f"options[{index}].effects[{number}].derived_flags_changed", params, lists
            )
            flag = params.changed_flag()
            where = f"options[{index}].effects[{number}].flag"
            if flag is None:
                continue
            if flag not in flags:
                errors.append(f"{where}: {flag!r} isn't a flag in lists.yaml")
            elif flag in derived:
                errors.append(
                    f"{where}: {flag!r} is a derived flag; "
                    "content may require or block it, never set or clear it (AD-16)"
                )
    if event.sender is not None and event.sender.id not in {s.id for s in lists.senders}:
        errors.append(f"sender.id: {event.sender.id!r} isn't a sender in lists.yaml")
    for code in event.lk20:
        if code != NO_LK20 and code not in lists.lk20_codes:
            errors.append(f"lk20: {code!r} isn't an LK20 code in lists.yaml")
    return errors


def _source_errors(event: Event | GiftEvent) -> list[str]:
    return [
        f"source[{index}].param: {ref.param!r} isn't a figure in the config"
        for index, ref in enumerate(event.source)
        if ref.param is not None and ref.param not in ConfigFigures.model_fields
    ]


def _option_amounts(event: Event | GiftEvent) -> Iterator[tuple[int, str, int]]:
    """(option index, field, kroner) for every amount an option states."""
    for index, option in enumerate(event.options):
        if isinstance(option, Option):
            for number, params in enumerate(option.typed_effects or []):
                for name, amount in params.amounts():
                    yield index, f"effects[{number}].{name}", amount
        elif option.price is not None:
            yield index, "price", option.price


def _amount_errors(event: Event | GiftEvent, figures: ConfigFigures) -> list[str]:
    """Every amount equals a cited param's value; a regular event with a citation is exempt.

    A gift event is never exempt: each purchase price is a config figure (FR-11).
    """
    # An unknown param is already its own error. A citation exempts a regular event only.
    refs = [ref for ref in event.source if ref.param is not None or isinstance(event, Event)]
    if any(ref.param not in ConfigFigures.model_fields for ref in refs):
        return []
    cited: set[int] = set()
    for ref in event.source:
        if ref.param in ConfigFigures.model_fields:
            value = getattr(figures, ref.param).value
            if isinstance(value, int) and not isinstance(value, bool):
                cited.add(value)
    errors = []
    for index, name, amount in _option_amounts(event):
        if amount and amount not in cited:
            errors.append(
                f"options[{index}].{name}: {amount} isn't the value of a cited param "
                f"({', '.join(r.param for r in event.source if r.param)})"
            )
    return errors


def _gift_amounts(figures: ConfigFigures) -> range:
    """Every gift amount the config can draw (FR-11)."""
    low, high, step = (
        figures.pengegave_min.value,
        figures.pengegave_max.value,
        figures.pengegave_step.value,
    )
    return range(low, high + 1, step)


def _gift_errors(event: GiftEvent, figures: ConfigFigures) -> list[str]:
    """Every possible amount shows 2-4 options, and every shown price is affordable.

    No option is ever locked on surface 07, so an unaffordable purchase must not be shown.
    """
    errors = []
    for amount in _gift_amounts(figures):
        shown = [(i, o) for i, o in enumerate(event.options) if o.shown_for(amount)]
        if not GIFT_MIN_SHOWN <= len(shown) <= GIFT_MAX_SHOWN:
            errors.append(
                f"options: a gift of {amount} shows {len(shown)} options "
                f"(needs {GIFT_MIN_SHOWN}-{GIFT_MAX_SHOWN})"
            )
        for index, option in shown:
            if not option.eligible_for(amount):
                errors.append(
                    f"options[{index}].price: {option.split(amount)[1]} is more than a gift of "
                    f"{amount} it is shown for"
                )
    return errors


# The placeholders the gift's views fill in each text; every other text has none.
_GIFT_EVENT_PLACEHOLDERS: dict[str, frozenset[str]] = {
    "title": frozenset(),
    "text": frozenset({"amount"}),
}
_GIFT_OPTION_TEXTS = ("text", "result", "marker", "tip")


def _gift_placeholder_errors(event: GiftEvent) -> list[str]:
    """`build_gift` fills only `{amount}` in `text`; any other placeholder would raise or
    show raw, so it is refused here."""
    fields = [
        (name, getattr(event, name), allowed) for name, allowed in _GIFT_EVENT_PLACEHOLDERS.items()
    ]
    for index, option in enumerate(event.options):
        for name in _GIFT_OPTION_TEXTS:
            fields.append((f"options[{index}].{name}", getattr(option, name), frozenset()))
    errors = []
    for where, text, allowed in fields:
        if text is None:
            continue
        for token in PLACEHOLDER.findall(text):
            name = placeholder_name(token)
            if name not in allowed:
                errors.append(
                    f"{where}: the gift event can't use {{{name}}} here "
                    f"(allowed: {', '.join(sorted(allowed)) or 'none'})"
                )
    return errors


# A regular event's texts that the result screen shows as written (`render_result`):
# the option's heading and marker, and each flag change's text. A placeholder in them
# would show raw, so it is refused here. Title, text and option texts are rendered.
_RAW_EVENT_TEXT = re.compile(r"^options\[\d+\]\.(result|marker|effects\[\d+\]\.text)$")


# The placeholders the phone's copy of an event fills in its `sender.text` (Story 5.1).
_SENDER_TEXT_PLACEHOLDERS = frozenset({"nickname", "month"})


def _event_placeholder_errors(event: Event) -> list[str]:
    errors = []
    if event.sender is not None:
        for token in PLACEHOLDER.findall(event.sender.text):
            name = placeholder_name(token)
            if name not in _SENDER_TEXT_PLACEHOLDERS:
                errors.append(
                    f"sender.text: the phone's copy can't use {{{name}}} "
                    f"(allowed: {', '.join(sorted(_SENDER_TEXT_PLACEHOLDERS))})"
                )
    for where, text in game_texts(event):
        if not _RAW_EVENT_TEXT.match(where):
            continue
        for token in PLACEHOLDER.findall(text):
            errors.append(
                f"{where}: the result screen shows this text as written, "
                f"so it can't use {{{placeholder_name(token)}}}"
            )
    return errors


def gift_count_errors(events: Mapping[str, Event | GiftEvent]) -> list[str]:
    """The library has exactly one gift event, the one every playthrough shares (FR-11)."""
    gifts = sorted(event.id for event in events.values() if isinstance(event, GiftEvent))
    if len(gifts) == 1:
        return []
    if not gifts:
        return ["the library has no gift event (type: gift); it needs exactly one"]
    return [f"the library has {len(gifts)} gift events ({', '.join(gifts)}); it needs exactly one"]


def _boomerang_errors(event: Event, events: Mapping[str, Event | GiftEvent]) -> list[str]:
    boomerang = event.boomerang
    if boomerang is None:
        return []
    others = [
        other
        for other in events.values()
        if isinstance(other, Event)
        and other.id != event.id
        and other.boomerang is not None
        and other.boomerang.pair == boomerang.pair
    ]
    openers = [o for o in others if o.boomerang is not None and o.boomerang.role == "opener"]
    follow_ups = [o for o in others if o.boomerang is not None and o.boomerang.role == "follow_up"]
    if boomerang.role == "opener":
        if openers:
            return [f"boomerang.pair: {boomerang.pair!r} has another opener, {openers[0].id}"]
        if not follow_ups:
            return [f"boomerang.pair: {boomerang.pair!r} has no follow-up"]
        if len(follow_ups) > 1:
            return [f"boomerang.pair: {boomerang.pair!r} has more than one follow-up"]
        return []
    if follow_ups:
        return [f"boomerang.pair: {boomerang.pair!r} has another follow-up, {follow_ups[0].id}"]
    if not openers:
        return [f"boomerang.pair: {boomerang.pair!r} has no opener"]
    if len(openers) > 1:
        return [f"boomerang.pair: {boomerang.pair!r} has more than one opener"]
    opener = openers[0]
    if not set(event.requires_flags) & opener.flags_set:
        return [
            f"requires_flags: a follow-up must require a flag that an option of its opener "
            f"{opener.id} sets"
        ]
    return []


def option_flags(option: Option) -> frozenset[str]:
    """The flags an event option's typed effects set (an untyped effect sets none)."""
    return frozenset(
        flag
        for effect in option.effects
        if effect.typed is not None
        for flag in effect.typed.flags_set()
    )


def opener_months(opener: Event, figures: ConfigFigures, age: int | None = None) -> list[int]:
    """The active months an opener can be drawn in by its age range, its longest delay
    landing by the last active month (Story 5.5); its flags aren't read. With `age`, only
    the months of that in-game year (Story 8.11, #378: the size gate per year counts an
    opener only in a year it can be drawn in)."""
    return [
        month
        for month in range(1, LAST_MONTH + 1)
        if is_active(figures, month)
        and (age is None or age_in_months(month) // 12 == age)
        and opener.age.from_months <= age_in_months(month) <= opener.age.to_months
        and opener_drawable(opener, month, figures)
    ]


def regular_take_months(opener: Event, figures: ConfigFigures) -> list[int]:
    """The months a follow-up of `opener` arrives in on the regular schedule: for each
    drawable opener month and each delay, the first active month at or after the due
    month."""
    delay = opener.boomerang.delay if opener.boomerang is not None else None
    if delay is None:
        return []
    taken = {
        first_active_from(figures, month + months)
        for month in opener_months(opener, figures)
        for months in range(delay.min, delay.max + 1)
    }
    return sorted(month for month in taken if month is not None)


def _pair_opener(event: Event, events: Mapping[str, Event | GiftEvent]) -> Event | None:
    """A follow-up's one opener, or None (`_boomerang_errors` reports any other count)."""
    boomerang = event.boomerang
    if boomerang is None:
        return None
    openers = [
        other
        for other in events.values()
        if isinstance(other, Event)
        and other.boomerang is not None
        and other.boomerang.pair == boomerang.pair
        and other.boomerang.role == "opener"
    ]
    return openers[0] if len(openers) == 1 else None


def _follow_up_reach_errors(
    event: Event, events: Mapping[str, Event | GiftEvent], figures: ConfigFigures
) -> list[str]:
    """An opener that is never drawable, or a follow-up whose age range misses a month its
    opener can make it due in (Story 5.5, #179)."""
    boomerang = event.boomerang
    if boomerang is None:
        return []
    if boomerang.role == "opener":
        if opener_months(event, figures):
            return []
        longest = boomerang.delay.max if boomerang.delay is not None else 0
        return [
            f"boomerang.delay: the opener is never drawable: no active month in its age range "
            f"lets its longest delay ({longest} months) land by the last active month"
        ]
    opener = _pair_opener(event, events)
    if opener is None:
        return []
    missed = [
        month
        for month in regular_take_months(opener, figures)
        if not event.age.from_months <= age_in_months(month) <= event.age.to_months
    ]
    if not missed:
        return []
    months = ", ".join(str(month) for month in missed)
    return [
        f"age: {event.age.from_}-{event.age.to} misses month(s) {months}, where it can arrive "
        f"after its opener {opener.id}"
    ]


def _text_item_errors(item: TextItem, texts: Mapping[str, TextItem]) -> list[str]:
    """A text's placeholders: declared = used, and only those its kind supplies (AD-13);
    and its (kind, key) is used once in the library."""
    errors = []
    used = {placeholder_name(token) for token in PLACEHOLDER.findall(item.text)}
    declared = set(item.placeholders)
    if used != declared:
        errors.append(f"placeholders: declares {sorted(declared)} but the text uses {sorted(used)}")
    allowed = allowed_placeholders(item.kind, item.key)
    for name in sorted(declared | used):
        if name not in allowed:
            errors.append(
                f"placeholders: kind {item.kind!r} can't use {{{name}}} in {item.key!r} "
                f"(allowed: {', '.join(sorted(allowed)) or 'none'})"
            )
    others = sorted(
        other.id
        for other in texts.values()
        if other.id != item.id and (other.kind, other.key) == (item.kind, item.key)
    )
    if others:
        errors.append(f"key: {item.kind} {item.key!r} is also the key of {', '.join(others)}")
    return errors


def missing_text_keys(texts: Mapping[str, TextItem]) -> list[str]:
    """Every key the engine asks for that the library has no text for."""
    present = {(item.kind, item.key) for item in texts.values()}
    return [
        f"kind {kind!r} has no text with the key {key!r}"
        for kind, keys in REQUIRED_TEXT_KEYS.items()
        for key in keys
        if (kind, key) not in present
    ]


def disclosure_group_errors(lists: Lists) -> list[str]:
    """«Om tallene»'s groups list each of `DISCLOSURE_IDS` exactly once (Story 9.3)."""
    listed = [item.id for group in lists.disclosure_groups for item in group.items]
    errors = [
        f"disclosure_groups: {id!r} is listed {listed.count(id)} times"
        for id in sorted(set(listed), key=DISCLOSURE_IDS.index)
        if listed.count(id) > 1
    ]
    errors += [
        f"disclosure_groups: {id!r} isn't in any group" for id in DISCLOSURE_IDS if id not in listed
    ]
    return errors


def _room_state_errors(item: RoomState, lists: Lists | None) -> list[str]:
    """The layer and the flags are in `lists.yaml`; the texts are shown as written."""
    errors = []
    if lists is not None:
        if item.layer not in lists.room_layers:
            errors.append(f"layer: {item.layer!r} isn't a room layer in lists.yaml")
        for where, names in (("requires", item.requires), ("blocks", item.blocks)):
            for name in names:
                if name not in lists.flag_names:
                    errors.append(f"{where}: {name!r} isn't a flag in lists.yaml")
    # Every game text, so a text field added later can't slip past `as_written` (#289).
    for where, text in game_texts(item):
        for token in PLACEHOLDER.findall(text):
            errors.append(
                f"{where}: the room's texts are shown as written, "
                f"so it can't use {{{placeholder_name(token)}}}"
            )
    return errors


def _arrival_flags(item: Message) -> list[tuple[str, list[str]]]:
    """The flags a message's arrival reads, by field: a drawn one's, an offer's, a drawn
    offer's (Story 8.4) and the employer's extra shifts' (#416)."""
    arrival = item.arrival
    if isinstance(arrival, DrawnArrival | DrawnOfferArrival | EmployerArrival):
        return [
            ("arrival.requires_flags", arrival.requires_flags),
            ("arrival.blocks_flags", arrival.blocks_flags),
        ]
    if isinstance(arrival, OfferArrival):
        return [("arrival.blocks_flags", arrival.blocks_flags)]
    return []


def _offer_row_errors(item: Message, figures: ConfigFigures) -> list[str]:
    """An offer message names an FR-18 row with offer months (Story 5.3)."""
    if not isinstance(item.arrival, OfferArrival):
        return []
    option = item.arrival.option
    if option in offered_options(figures.unlock_table.value):
        return []
    return [f"arrival.option: {option!r} has no offer months in the config's unlock_table"]


def _chance_errors(item: Message, figures: ConfigFigures) -> list[str]:
    """A drawn offer's chance names a `Rate` figure of the config from 0 to 1 (Story 8.4)."""
    arrival = item.arrival
    if not isinstance(arrival, DrawnOfferArrival):
        return []
    figure = getattr(figures, arrival.chance, None)
    if arrival.chance not in ConfigFigures.model_fields or figure is None:
        return [f"arrival.chance: {arrival.chance!r} isn't a figure in the config"]
    value = figure.value
    if not isinstance(value, Decimal):
        return [f"arrival.chance: {arrival.chance!r} isn't a rate figure"]
    if not 0 <= value <= 1:
        return [f"arrival.chance: {arrival.chance!r} must be from 0 to 1"]
    return []


def _message_errors(
    item: Message, lists: Lists | None, figures: ConfigFigures | None = None
) -> list[str]:
    """The sender and the flags a drawn message or an offer reads are in `lists.yaml`, an
    offer names an FR-18 row with offer months, and the text uses only `{nickname}`,
    `{month}` and what its arrival stores (`{amount}` for a bank message)."""
    errors = []
    if lists is not None:
        if item.sender not in {sender.id for sender in lists.senders}:
            errors.append(f"sender: {item.sender!r} isn't a sender in lists.yaml")
        for where, names in _arrival_flags(item):
            errors += [
                f"{where}: {name!r} isn't a flag in lists.yaml"
                for name in names
                if name not in lists.flag_names
            ]
    if figures is not None:
        errors += _offer_row_errors(item, figures)
        errors += _chance_errors(item, figures)
    allowed = item.allowed_placeholders
    listed = set(lists.placeholders) if lists is not None else None
    for token in PLACEHOLDER.findall(item.text):
        name = placeholder_name(token)
        # An unlisted one is already `_text_errors`' error.
        if name not in allowed and (listed is None or name in listed):
            article = "an" if item.arrival.type[0] in "aeiou" else "a"
            errors.append(
                f"text: {article} {item.arrival.type} message can't use {{{name}}} "
                f"(allowed: {', '.join(sorted(allowed))})"
            )
    return errors


def message_errors(messages: Mapping[str, Message]) -> list[str]:
    """The library-level message rule (Story 5.2): exactly one bank message per goal 1
    threshold and exactly one savings-interest message, so the triggers always have a
    text. Story 5.3: at most one offer message per option, so an offer month never sends
    two. That every offer row has its message is the content check's offer gate. Story
    8.4: at most one drawn offer per offer kind, so the slice that answers it finds one.
    Story 8.5: at most one family gift per gift kind, so a gift never sends two. Story 9.5:
    exactly one savings-target bank message per threshold, as goal 1's."""
    errors = []
    for name, arrival_type in (
        ("goal_threshold", GoalThresholdArrival),
        ("savings_target", SavingsTargetArrival),
    ):
        for threshold in GOAL_THRESHOLDS:
            ids = sorted(
                message.id
                for message in messages.values()
                if isinstance(message.arrival, arrival_type)
                and message.arrival.threshold == threshold
            )
            if len(ids) != 1:
                found = ", ".join(ids) if ids else "none"
                errors.append(
                    f"{name} {threshold}: needs exactly one message, found {len(ids)} ({found})"
                )
    interest = sorted(
        message.id
        for message in messages.values()
        if isinstance(message.arrival, SavingsInterestArrival)
    )
    if len(interest) != 1:
        found = ", ".join(interest) if interest else "none"
        errors.append(
            f"savings_interest: needs exactly one message, found {len(interest)} ({found})"
        )
    by_option: dict[str, list[str]] = {}
    for message in messages.values():
        if isinstance(message.arrival, OfferArrival):
            by_option.setdefault(message.arrival.option, []).append(message.id)
    for option, ids in sorted(by_option.items()):
        if len(ids) > 1:
            errors.append(
                f"offer {option}: needs at most one message, found {len(ids)} "
                f"({', '.join(sorted(ids))})"
            )
    by_kind: dict[str, list[str]] = {}
    for message in messages.values():
        if isinstance(message.arrival, DrawnOfferArrival):
            by_kind.setdefault(message.arrival.offer, []).append(message.id)
    for kind, ids in sorted(by_kind.items()):
        if len(ids) > 1:
            errors.append(
                f"drawn_offer {kind}: needs at most one message, found {len(ids)} "
                f"({', '.join(sorted(ids))})"
            )
    by_gift: dict[str, list[str]] = {}
    for message in messages.values():
        if isinstance(message.arrival, FamilyGiftArrival):
            by_gift.setdefault(message.arrival.gift, []).append(message.id)
    for gift, ids in sorted(by_gift.items()):
        if len(ids) > 1:
            errors.append(
                f"family_gift {gift}: needs at most one message, found {len(ids)} "
                f"({', '.join(sorted(ids))})"
            )
    # #416: `work` reads the extra shifts' FR-55 flags from the lowest id only, so a second
    # message's flags would be loaded and never read.
    extra = sorted(
        message.id
        for message in messages.values()
        if isinstance(message.arrival, EmployerArrival) and message.arrival.answer == "extra_shifts"
    )
    if len(extra) > 1:
        errors.append(
            f"employer extra_shifts: needs at most one message, found {len(extra)} "
            f"({', '.join(extra)})"
        )
    return errors


def family_gift_errors(messages: Mapping[str, Message], figures: ConfigFigures) -> list[str]:
    """Story 8.5 (review): when the library's config can give the car licence as the
    family's gift (a `car_licence` row in the FR-18 table and `car_licence_gift_chance`
    above 0), the library has its `family_gift` message, so a gift never comes without
    the family's message (FR-55)."""
    rows = {row.option for row in figures.unlock_table.value}
    if CAR_LICENCE_GIFT not in rows or figures.car_licence_gift_chance.value <= 0:
        return []
    if any(
        isinstance(message.arrival, FamilyGiftArrival) and message.arrival.gift == CAR_LICENCE_GIFT
        for message in messages.values()
    ):
        return []
    return [
        f"family_gift {CAR_LICENCE_GIFT}: the config gives it (car_licence_gift_chance "
        f"{figures.car_licence_gift_chance.value}) but no message has this arrival"
    ]


def _open_option_errors(item: OpenOption, ctx: CheckContext) -> list[str]:
    """An open option (Story 5.4): its held flag and its conditions' flags are derived
    flags in `lists.yaml` (facts only, AD-16), its effects' kinds are listed and the flags
    they change are listed content flags, no effect pays or costs money (the price is the
    row's) or is answered by its own action (#419: Story 7.4's `family_help`, which only a
    regular event's option can ask), one effect per exclusive key, it has a row in the
    config's FR-18 table, and its texts are shown as written, so they hold no placeholder.
    FR-48's rule and the held flag of a one-at-a-time option are the model's."""
    errors = []
    lists = ctx.lists
    if lists is not None:
        flags, derived = lists.flag_names, lists.derived_flags
        named = [("held_flag", item.held_flag)] if item.held_flag is not None else []
        named += [(f"requires[{i}].flag", c.flag) for i, c in enumerate(item.requires)]
        for where, flag in named:
            if flag not in flags:
                errors.append(f"{where}: {flag!r} isn't a flag in lists.yaml")
            elif flag not in derived:
                errors.append(
                    f"{where}: {flag!r} isn't a derived flag; an open option reads facts only "
                    "(AD-16)"
                )
        for j, ref in enumerate(item.effects):
            if ref.typed is not None:
                errors += _derived_changed_errors(
                    f"effects[{j}].derived_flags_changed", ref.typed, lists
                )
            changed = ref.typed.changed_flag() if ref.typed is not None else None
            if changed is None:
                continue
            if changed not in flags:
                errors.append(f"effects[{j}].flag: {changed!r} isn't a flag in lists.yaml")
            elif changed in derived:
                errors.append(
                    f"effects[{j}].flag: {changed!r} is a derived flag; "
                    "content may require or block it, never set or clear it (AD-16)"
                )
    seen: dict[str, int] = {}
    for j, ref in enumerate(item.effects):
        if ref.typed is not None and ref.typed.money() != 0:
            errors.append(
                f"effects[{j}]: an open option's effect can't pay or cost money; "
                "its price is the FR-18 row's"
            )
        action = ref.typed.own_action() if ref.typed is not None else None
        if action is not None:
            # `take_option` refuses such an item (Story 7.4); the check says so first (#419).
            errors.append(
                f"effects[{j}]: {ref.kind!r} is answered by its own action ({action!r}), "
                "which only a regular event's option has; an open option is taken with "
                "take_option"
            )
        key = ref.typed.exclusive_key() if ref.typed is not None else None
        if key is None:
            continue
        if key in seen:
            errors.append(
                f"effects[{j}]: a second effect on {key} (effects[{seen[key]}] has it); "
                "an option has one"
            )
        else:
            seen[key] = j
    if ctx.figures is not None and item.id not in {
        row.option for row in ctx.figures.unlock_table.value
    }:
        errors.append(f"id: {item.id!r} has no row in the config's unlock_table")
    for where, text in game_texts(item):
        for token in PLACEHOLDER.findall(text):
            errors.append(
                f"{where}: an open option's texts are shown as written, "
                f"so it can't use {{{placeholder_name(token)}}}"
            )
    return errors


# The FR-18 rows whose offer message is a plain message with no open option (#431): the
# consumer loan is taken in Penger through `credit`'s own `take_loan`, whose loan offer
# shows the cost in kroner, the tip, the teaching point and why it can't be taken, so its
# offer (M-130) needs no item and its thread shows the bubble only.
PLAIN_OFFER_OPTIONS: frozenset[str] = frozenset({"consumer_loan"})


def option_errors(
    options: Mapping[str, OpenOption], messages: Mapping[str, Message]
) -> dict[str, list[str]]:
    """The library-level open-option rule (Story 5.4), by message id: an offer message
    points to an open option, so its option has an item in `options/`, but for a plain
    offer (`PLAIN_OFFER_OPTIONS`, the consumer loan's, #431). Story 8.4 (review of #405): a
    drawn offer needs the item of what it gives (`DRAWN_OFFER_ITEMS`, the gift moped's
    `moped`), whose condition and texts its card reads."""
    errors: dict[str, list[str]] = {}
    for message in messages.values():
        arrival = message.arrival
        if (
            isinstance(arrival, OfferArrival)
            and arrival.option not in options
            and arrival.option not in PLAIN_OFFER_OPTIONS
        ):
            errors[message.id] = [
                f"arrival.option: {arrival.option!r} has no open option in options/"
            ]
        if isinstance(arrival, DrawnOfferArrival):
            item = DRAWN_OFFER_ITEMS[arrival.offer]
            if item not in options:
                errors[message.id] = [
                    f"arrival.offer: {arrival.offer!r} needs the open option {item!r} in options/"
                ]
    return errors


def _expense_errors(item: Expense, ctx: CheckContext) -> list[str]:
    """The kind and the flags are in `lists.yaml`, the amount is an `int` figure of the
    config above 0 kr, the cause is an expense cause, and the name is shown as written."""
    errors = []
    lists = ctx.lists
    if lists is not None:
        if item.kind not in lists.expense_kinds:
            errors.append(f"kind: {item.kind!r} isn't an expense kind in lists.yaml")
        for where, names in (
            ("requires_flags", item.requires_flags),
            ("blocks_flags", item.blocks_flags),
        ):
            errors += [
                f"{where}: {name!r} isn't a flag in lists.yaml"
                for name in names
                if name not in lists.flag_names
            ]
    if item.amount not in ConfigFigures.model_fields:
        errors.append(f"amount: {item.amount!r} isn't a figure in the config")
    elif ctx.figures is not None:
        value = getattr(ctx.figures, item.amount).value
        if isinstance(value, bool) or not isinstance(value, int):
            errors.append(f"amount: {item.amount!r} isn't a figure of whole kroner")
        elif value <= 0:
            errors.append(f"amount: {item.amount!r} must be above 0 kr")
    if item.cause not in EXPENSE_CAUSES:
        allowed = ", ".join(sorted(EXPENSE_CAUSES))
        errors.append(f"cause: {item.cause!r} isn't an expense cause ({allowed})")
    for where, text in game_texts(item):
        errors += [
            f"{where}: an expense's name is shown as written, "
            f"so it can't use {{{placeholder_name(token)}}}"
            for token in PLACEHOLDER.findall(text)
        ]
    return errors


def expense_errors(expenses: Mapping[str, Expense]) -> list[str]:
    """The library-level expense rule (Story 3.5): a library with expenses has at least one
    with no flags whose age range is the whole game, so the yearly draw and the fallback
    for an expense that no longer fits always find one."""
    if not expenses or any(expense.is_general for expense in expenses.values()):
        return []
    return [
        "the library has no general expense (no requires_flags or blocks_flags, age "
        "15y0m-19y11m); a library with expenses needs one"
    ]


def _activity_errors(item: Activity, ctx: CheckContext) -> list[str]:
    """The kind, the mechanism and the flags are in `lists.yaml`, the price is an `int`
    figure of the config above 0 kr, and the texts are shown as written (Story 6.1)."""
    errors = []
    lists = ctx.lists
    if lists is not None:
        if item.kind not in [kind.id for kind in lists.activity_kinds]:
            errors.append(f"kind: {item.kind!r} isn't an activity kind in lists.yaml")
        if item.mechanism not in lists.mechanisms:
            errors.append(f"mechanism: {item.mechanism!r} isn't a mechanism in lists.yaml")
        for where, names in (
            ("requires_flags", item.requires_flags),
            ("blocks_flags", item.blocks_flags),
        ):
            errors += [
                f"{where}: {name!r} isn't a flag in lists.yaml"
                for name in names
                if name not in lists.flag_names
            ]
    if item.price is not None:
        value = getattr(ctx.figures, item.price, None) if ctx.figures is not None else None
        if item.price not in ConfigFigures.model_fields:
            errors.append(f"price: {item.price!r} isn't a figure in the config")
        elif value is not None and (
            isinstance(value.value, bool) or not isinstance(value.value, int)
        ):
            errors.append(f"price: {item.price!r} isn't a figure of whole kroner")
        elif not item.price.startswith(PRICE_PREFIX):
            # A whole-kroner figure that isn't a price, like `start_year` (PR #379).
            errors.append(f"price: {item.price!r} isn't a price figure (price_…)")
        elif value is not None and value.value <= 0:
            errors.append(f"price: {item.price!r} must be above 0 kr; a free activity has no price")
    for where, text in game_texts(item):
        for token in PLACEHOLDER.findall(text):
            errors.append(
                f"{where}: an activity's texts are shown as written, "
                f"so it can't use {{{placeholder_name(token)}}}"
            )
    return errors


# An activity's price figure is one of the config's prices (PR #379).
PRICE_PREFIX = "price_"
# FR-53: the library's basic activities, and the free general ones among them.
ACTIVITY_MIN_BASIC = 5
ACTIVITY_MIN_FREE = 2


def activity_errors(activities: Mapping[str, Activity]) -> list[str]:
    """The library-level activity rule (Story 6.1, FR-53): a library with activities has
    at least 5 basic ones, at least 2 of them free with no flags and every age."""
    if not activities:
        return []
    basic = [a for a in activities.values() if a.availability == "basic"]
    errors = []
    if len(basic) < ACTIVITY_MIN_BASIC:
        errors.append(
            f"the library has {len(basic)} basic activities; it needs at least {ACTIVITY_MIN_BASIC}"
        )
    free = [a for a in basic if a.is_free and a.is_general]
    if len(free) < ACTIVITY_MIN_FREE:
        errors.append(
            f"the library has {len(free)} free basic activities with no flags and age "
            f"15y0m-19y11m; it needs at least {ACTIVITY_MIN_FREE}"
        )
    return errors


def invitation_errors(
    activities: Mapping[str, Activity], messages: Mapping[str, Message]
) -> list[str]:
    """The library-level invitation rule (Story 6.2, FR-53, FR-55): each invitation's
    activity exists and is an invitation activity, the message's age range lies inside the
    activity's, and its required and blocking flags include the activity's; every
    invitation activity has at least one invitation message."""
    errors = []
    invited: set[str] = set()
    for message in messages.values():
        if message.kind != "invitation" or message.activity is None:
            continue
        where = f"{message.id}: activity {message.activity!r}"
        activity = activities.get(message.activity)
        if activity is None:
            errors.append(f"{where} isn't an activity in the library")
            continue
        if activity.availability != "invitation":
            errors.append(f"{where} isn't an invitation activity")
            continue
        invited.add(activity.id)
        arrival = message.arrival
        if not isinstance(arrival, DrawnArrival):
            continue
        if not (
            activity.age.from_months <= arrival.age.from_months
            and arrival.age.to_months <= activity.age.to_months
        ):
            errors.append(
                f"{where}: the message's age range {arrival.age.from_}-{arrival.age.to} "
                f"isn't inside the activity's {activity.age.from_}-{activity.age.to}"
            )
        for field_name, own, needed in (
            ("requires_flags", arrival.requires_flags, activity.requires_flags),
            ("blocks_flags", arrival.blocks_flags, activity.blocks_flags),
        ):
            missing = sorted(set(needed) - set(own))
            if missing:
                errors.append(
                    f"{where}: arrival.{field_name} must include the activity's "
                    f"({', '.join(missing)})"
                )
    for activity in activities.values():
        if activity.availability == "invitation" and activity.id not in invited:
            errors.append(f"{activity.id}: an invitation activity needs an invitation message")
    return errors


# FR-17's invitation activities (Story 8.11: the content check's library gate; at most 20
# is a target, not a gate) and FR-17's follow-ups met per seeded playthrough on average.
INVITATION_ACTIVITIES_MIN = 12
FOLLOW_UPS_PER_RUN_MIN = 3


# A layer's flags are few (three in v1), so trying every combination is cheap; this bound
# keeps a content slip from making the check explode.
ROOM_MAX_LAYER_FLAGS = 10


def room_errors(states: Mapping[str, RoomState], lists: Lists) -> list[str]:
    """For each room layer, exactly one state matches every combination of the flags its
    states name (PRD addendum «Room state schema»); a (layer, state) pair is used once."""
    errors = []
    for layer in lists.room_layers:
        own = [state for state in states.values() if state.layer == layer]
        names = [state.state for state in own]
        for name in sorted({n for n in names if names.count(n) > 1}):
            ids = ", ".join(sorted(s.id for s in own if s.state == name))
            errors.append(f"room layer {layer!r}: the state {name!r} is used by {ids}")
        flags = sorted({flag for state in own for flag in (*state.requires, *state.blocks)})
        if len(flags) > ROOM_MAX_LAYER_FLAGS:
            errors.append(
                f"room layer {layer!r}: its states name {len(flags)} flags "
                f"(at most {ROOM_MAX_LAYER_FLAGS})"
            )
            continue
        for size in range(len(flags) + 1):
            for chosen in combinations(flags, size):
                set_flags = frozenset(chosen)
                matching = sorted(state.id for state in own if state.matches(set_flags))
                if len(matching) == 1:
                    continue
                shown = ", ".join(chosen) or "no flags"
                found = f"{len(matching)} ({', '.join(matching)})" if matching else "none"
                errors.append(
                    f"room layer {layer!r}: with {shown} set, {found} of its states match; "
                    "exactly one must"
                )
    return errors


def check_item(kind: Kind, raw: Any, ctx: CheckContext) -> tuple[BaseModel | None, list[str]]:
    """Check one item: its schema, then names, references and the year, month and amount
    rules."""
    item, errors = parse_item(kind, raw)
    if item is None:
        return None, errors
    if isinstance(item, Event):
        if ctx.lists is not None:
            errors += _effect_kind_errors(item, ctx.lists)
        if errors:
            return None, errors
        item, errors = typed_effects(item, ctx.effects)
        if errors:
            return None, errors
        errors += _effect_rule_errors(item)
        errors += _source_errors(item)
        if ctx.figures is not None:
            errors += _amount_errors(item, ctx.figures)
        if ctx.lists is not None:
            errors += _name_errors(item, ctx.lists)
        pair_errors = _boomerang_errors(item, ctx.events)
        errors += pair_errors
        if not pair_errors and ctx.figures is not None:
            errors += _follow_up_reach_errors(item, ctx.events, ctx.figures)
        errors += _text_errors(item, ctx.lists)
        errors += _event_placeholder_errors(item)
    elif isinstance(item, GiftEvent):
        errors += _source_errors(item)
        if ctx.figures is not None:
            errors += _amount_errors(item, ctx.figures)
            errors += _gift_errors(item, ctx.figures)
        if ctx.lists is not None:
            errors += _common_name_errors(item, ctx.lists)
        errors += _text_errors(item, ctx.lists)
        errors += _gift_placeholder_errors(item)
    elif isinstance(item, CrisisEvent):
        # Story 7.7: a crisis event's names, sources and text rules, as an event's; its
        # steps' placeholders and engine options are the model's own validators.
        errors += _source_errors(item)
        if ctx.lists is not None:
            errors += _common_name_errors(item, ctx.lists)
        errors += _text_errors(item, ctx.lists)
    elif isinstance(item, Lists):
        errors += _text_errors(item, item)
        errors += _effect_kinds_list_errors(item, ctx.effects)
        errors += _mechanism_list_errors(item)
    elif isinstance(item, TextItem):
        errors += _text_item_errors(item, ctx.texts)
        errors += _text_errors(item, ctx.lists)
    elif isinstance(item, RoomState):
        errors += _room_state_errors(item, ctx.lists)
        errors += _text_errors(item, ctx.lists, as_written=True)
    elif isinstance(item, Message):
        errors += _message_errors(item, ctx.lists, ctx.figures)
        errors += _text_errors(item, ctx.lists)
    elif isinstance(item, Expense):
        errors += _expense_errors(item, ctx)
        errors += _text_errors(item, ctx.lists, as_written=True)
    elif isinstance(item, Activity):
        errors += _activity_errors(item, ctx)
        errors += _text_errors(item, ctx.lists, as_written=True)
    elif isinstance(item, OpenOption):
        # The kind is in `lists.yaml` before its handler is looked up, as for an event's
        # options, so an unknown kind names the list it's missing from (#378).
        if ctx.lists is not None:
            errors += _option_kind_errors(item, ctx.lists)
        if errors:
            return None, errors
        item, errors = typed_option_effects(item, ctx.effects)
        if errors:
            return None, errors
        errors += _open_option_errors(item, ctx)
        errors += _text_errors(item, ctx.lists, as_written=True)
    return (None, errors) if errors else (item, [])
