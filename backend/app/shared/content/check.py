"""The one item check (AD-7): schema, fixed-list names, references, year and month names.

`check_item(kind, raw, ctx)` checks a single item against a loaded library and
returns the item, or None, with every error it found. The loader and the content
check both call it, and nothing else repeats these checks. In V2 the same function
checks a generated item before a player sees it.
"""

import re
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from typing import Any, Literal

from pydantic import BaseModel, ValidationError

from app.shared.engine.content_model import (
    NO_LK20,
    REQUIRED_TEXT_KEYS,
    TEXT_KIND_PLACEHOLDERS,
    ConfigFigures,
    ConfigManifest,
    Event,
    LibraryManifest,
    Lists,
    TextItem,
    text_marker,
)

Kind = Literal["config_manifest", "figures", "library_manifest", "lists", "event", "text"]

MODELS: dict[Kind, type[BaseModel]] = {
    "config_manifest": ConfigManifest,
    "figures": ConfigFigures,
    "library_manifest": LibraryManifest,
    "lists": Lists,
    "event": Event,
    "text": TextItem,
}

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
PLACEHOLDER = re.compile(r"\{([^{}]*)\}")


@dataclass(frozen=True)
class CheckContext:
    """What an item is checked against: the library's lists and its other events."""

    lists: Lists | None = None
    # The library's named config, for the amounts its events cite.
    figures: ConfigFigures | None = None
    events: Mapping[str, Event] = field(default_factory=dict)
    texts: Mapping[str, TextItem] = field(default_factory=dict)


def _location(loc: tuple[int | str, ...]) -> str:
    parts: list[str] = []
    for part in loc:
        if isinstance(part, int):
            parts.append(f"[{part}]")
        else:
            parts.append(f".{part}" if parts else part)
    return "".join(parts) or "(top)"


def _schema_errors(exc: ValidationError) -> list[str]:
    errors = []
    for error in exc.errors(include_url=False):
        message = error["msg"].removeprefix("Value error, ")
        errors.append(f"{_location(error['loc'])}: {message}")
    return errors


def parse_item(kind: Kind, raw: Any) -> tuple[BaseModel | None, list[str]]:
    """The schema part only: the item, or None and its schema errors."""
    try:
        return MODELS[kind].model_validate(raw), []
    except ValidationError as exc:
        return None, _schema_errors(exc)


def game_texts(model: BaseModel, path: str = "") -> Iterator[tuple[str, str]]:
    """Every game text in the item, with its path. `source` texts are exempt."""
    for name, info in type(model).model_fields.items():
        value = getattr(model, name)
        where = f"{path}.{name}" if path else name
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


def _placeholder_name(token: str) -> str:
    """`{month}` or `{month:+3}`: the name before any argument."""
    return token.split(":", 1)[0].strip()


def _text_errors(model: BaseModel, lists: Lists | None) -> list[str]:
    listed = set(lists.placeholders) if lists is not None else set()
    errors = []
    for where, text in game_texts(model):
        for token in PLACEHOLDER.findall(text):
            if lists is not None and _placeholder_name(token) not in listed:
                errors.append(f"{where}: the placeholder {{{token}}} isn't in lists.yaml")
        stripped = PLACEHOLDER.sub(
            lambda m: " " if _placeholder_name(m.group(1)) in listed else m.group(0), text
        )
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
        for where, changes in (
            ("flags_set", option.flags_set),
            ("flags_cleared", option.flags_cleared),
        ):
            for change in changes:
                if change.flag not in flags:
                    errors.append(
                        f"options[{index}].{where}: {change.flag!r} isn't a flag in lists.yaml"
                    )
                elif change.flag in derived:
                    errors.append(
                        f"options[{index}].{where}: {change.flag!r} is a derived flag; "
                        "content may require or block it, never set or clear it (AD-16)"
                    )
    if event.sender is not None and event.sender.id not in {s.id for s in lists.senders}:
        errors.append(f"sender.id: {event.sender.id!r} isn't a sender in lists.yaml")
    for code in event.lk20:
        if code != NO_LK20 and code not in lists.lk20_codes:
            errors.append(f"lk20: {code!r} isn't an LK20 code in lists.yaml")
    return errors


def _source_errors(event: Event) -> list[str]:
    return [
        f"source[{index}].param: {ref.param!r} isn't a figure in the config"
        for index, ref in enumerate(event.source)
        if ref.param is not None and ref.param not in ConfigFigures.model_fields
    ]


def _amount_errors(event: Event, figures: ConfigFigures) -> list[str]:
    """Every amount equals a cited param's value; an event with a citation is exempt."""
    # A citation exempts the event; an unknown param is already its own error.
    if any(ref.param not in ConfigFigures.model_fields for ref in event.source):
        return []
    cited: set[int] = set()
    for ref in event.source:
        if ref.param in ConfigFigures.model_fields:
            value = getattr(figures, ref.param).value
            if isinstance(value, int) and not isinstance(value, bool):
                cited.add(value)
    errors = []
    for index, option in enumerate(event.options):
        for name, amount in (("money", abs(option.money)), ("monthly_cost", option.monthly_cost)):
            if amount and amount not in cited:
                errors.append(
                    f"options[{index}].{name}: {amount} isn't the value of a cited param "
                    f"({', '.join(r.param or '' for r in event.source)})"
                )
    return errors


def _boomerang_errors(event: Event, events: Mapping[str, Event]) -> list[str]:
    boomerang = event.boomerang
    if boomerang is None:
        return []
    others = [
        other
        for other in events.values()
        if other.id != event.id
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


def _text_item_errors(item: TextItem, texts: Mapping[str, TextItem]) -> list[str]:
    """A text's placeholders: declared = used, and only those its kind supplies (AD-13);
    and its (kind, key) is used once in the library."""
    errors = []
    used = {_placeholder_name(token) for token in PLACEHOLDER.findall(item.text)}
    declared = set(item.placeholders)
    if used != declared:
        errors.append(f"placeholders: declares {sorted(declared)} but the text uses {sorted(used)}")
    allowed = TEXT_KIND_PLACEHOLDERS.get(item.kind, frozenset())
    for name in sorted(declared | used):
        if name not in allowed:
            errors.append(
                f"placeholders: kind {item.kind!r} can't use {{{name}}} "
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


def check_item(kind: Kind, raw: Any, ctx: CheckContext) -> tuple[BaseModel | None, list[str]]:
    """Check one item: its schema, then names, references and the year and month rule."""
    item, errors = parse_item(kind, raw)
    if item is None:
        return None, errors
    if isinstance(item, Event):
        errors += _source_errors(item)
        if ctx.figures is not None:
            errors += _amount_errors(item, ctx.figures)
        if ctx.lists is not None:
            errors += _name_errors(item, ctx.lists)
        errors += _boomerang_errors(item, ctx.events)
        errors += _text_errors(item, ctx.lists)
    elif isinstance(item, Lists):
        errors += _text_errors(item, item)
    elif isinstance(item, TextItem):
        errors += _text_item_errors(item, ctx.texts)
        errors += _text_errors(item, ctx.lists)
    return (None, errors) if errors else (item, [])
