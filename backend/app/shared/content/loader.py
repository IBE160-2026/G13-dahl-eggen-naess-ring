"""Loads every content version into the content model at startup (AD-7).

`load_content(root, effects)` reads `config/<version>/` and `library/<version>/`,
checks every item through `check_item`, computes each version's fingerprint, and raises
`ContentLoadError` with every error it found, so a broken file stops startup.
`collect_content(root, effects)` returns what loaded and the errors instead; the content
check and `cli content fingerprint` use it. A version's fingerprint is kept only when
every file of it loaded and passed its checks; the only errors it may still have are the
freeze's own (the fingerprint mismatch, a frozen library naming an unfrozen config), so
the freeze workflow can print it (Story 10.3). A frozen library needs a frozen config
(AD-7, NFR-4); the config isn't hashed into the library, each keeps its own fingerprint.
`effects` is the kernel's effect table (`Kernel.effect_table`): an event's effects are
typed with it, and `lists.yaml` must name each kind's owner as the kernel has it (AD-21).

Layout: `config/vN/{manifest,figures}.yaml`; `library/vN/{manifest,lists}.yaml`,
`events/<id>.yaml`, `texts/<id>.yaml`, `room/<id>.yaml` (Story 8.1),
`messages/<id>.yaml` (Story 5.1), `expenses/<id>.yaml` (Story 3.5),
`options/<option>.yaml` (Story 5.4, keyed by the FR-18 option name) and
`activities/<id>.yaml` (Story 6.1), one file per item with the file stem equal to the item
id. `room/` may be left out by a library with no room layers, `expenses/` by a library
with no unexpected expenses (the engine then charges none), `options/` by a library with
no open option (none can be taken), and `activities/` by a library with nothing to plan
(engine fixtures, older trees); a library with any activity has at least 5 basic
activities, 2 of them free and general. Every offer
message's option has an item in `options/`. A library holds exactly one gift event
(`type: gift`), each room layer exactly one state for every combination of its flags,
`messages/` exactly one message per goal 1 threshold and one savings-interest message
(Story 5.2), and `expenses/`, when it has any, at least one general expense (no flags,
every age); all are checked here so startup fails, never a request.
"""

from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from app.shared.content.check import (
    CheckContext,
    EffectHandlers,
    Kind,
    activity_errors,
    check_item,
    disclosure_group_errors,
    expense_errors,
    family_gift_errors,
    gift_count_errors,
    invitation_errors,
    message_errors,
    missing_text_keys,
    option_errors,
    parse_item,
    room_errors,
)
from app.shared.content.fingerprint import fingerprint
from app.shared.content.yaml_io import load_yaml
from app.shared.engine.content_model import (
    Activity,
    ConfigFigures,
    ConfigManifest,
    ConfigVersion,
    ContentSet,
    Event,
    Expense,
    GiftEvent,
    LibraryManifest,
    LibraryVersion,
    Lists,
    Message,
    OpenOption,
    RoomState,
    TextItem,
    version_key,
)

CONFIG_FILES = {"manifest.yaml", "figures.yaml"}
LIBRARY_ENTRIES = {
    "manifest.yaml",
    "lists.yaml",
    "events",
    "texts",
    "room",
    "messages",
    "expenses",
    "options",
    "activities",
}
# Files the OS or an editor leaves behind; never content.
OS_FILES = {"thumbs.db", "desktop.ini"}


def _ignored(path: Path) -> bool:
    """Hidden files (`.DS_Store`, `.gitkeep`, ...) and OS files are skipped."""
    return path.name.startswith(".") or path.name.lower() in OS_FILES


class ContentLoadError(Exception):
    """The content didn't load; `errors` lists every problem, each with its file."""

    def __init__(self, errors: list[str]) -> None:
        self.errors = errors
        lines = "\n".join(f"  {error}" for error in errors)
        super().__init__(f"content failed to load ({len(errors)} errors):\n{lines}")


@dataclass
class LoadResult:
    """What loaded, and every error. A version with an error is left out of `content`."""

    content: ContentSet
    errors: list[str] = field(default_factory=list)
    # The fingerprint of each complete version: every file loaded and checked, with no
    # error left but the freeze's own (`cli content fingerprint`, Story 10.3).
    fingerprints: dict[str, str] = field(default_factory=dict)


class _Collector:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.errors: list[str] = []

    def where(self, path: Path) -> str:
        try:
            return path.relative_to(self.root).as_posix()
        except ValueError:
            return path.as_posix()

    def add(self, path: Path, messages: Iterable[str]) -> int:
        before = len(self.errors)
        self.errors += [f"{self.where(path)}: {message}" for message in messages]
        return len(self.errors) - before

    def read(self, path: Path) -> Any:
        if not path.is_file():
            self.add(path, ["missing"])
            return None
        data, errors = load_yaml(path)
        self.add(path, errors)
        return data

    def item(self, path: Path, kind: Kind, ctx: CheckContext) -> Any:
        raw = self.read(path)
        if raw is None:
            if path.is_file() and not self.errors_for(path):
                self.add(path, ["is empty"])
            return None
        item, errors = check_item(kind, raw, ctx)
        self.add(path, errors)
        return item

    def errors_for(self, path: Path) -> bool:
        prefix = f"{self.where(path)}: "
        return any(error.startswith(prefix) for error in self.errors)


def _version_dirs(collector: _Collector, folder: Path) -> list[tuple[str, Path]]:
    if not folder.is_dir():
        collector.add(folder, ["missing"])
        return []
    found = []
    for path in folder.iterdir():
        if _ignored(path):
            continue
        key = version_key(path.name)
        if not path.is_dir() or key is None:
            collector.add(path, ["isn't a version folder (vN or test-vN)"])
            continue
        found.append((key, path.name, path))
    return [(name, path) for _, name, path in sorted(found)]


def _unexpected(collector: _Collector, folder: Path, allowed: set[str]) -> None:
    for path in sorted(folder.iterdir()):
        if path.name not in allowed and not _ignored(path):
            collector.add(path, [f"isn't expected here (expected: {', '.join(sorted(allowed))})"])


def _check_frozen(
    collector: _Collector, folder: Path, manifest: ConfigManifest | LibraryManifest, computed: str
) -> None:
    if manifest.frozen and manifest.fingerprint != computed:
        collector.add(
            folder / "manifest.yaml",
            [
                f"fingerprint: the version is frozen and its fingerprint is "
                f"{manifest.fingerprint!r}, but the content gives {computed!r}; a frozen version "
                "allows text-only edits, so make a new version folder for this change"
            ],
        )


def _load_config(
    collector: _Collector, name: str, folder: Path, fingerprints: dict[str, str]
) -> tuple[ConfigVersion | None, bool]:
    """The config, when every file loaded and checked, and whether it has no error at all.
    A config whose only error is its freeze mismatch is returned, so its libraries are
    checked against it and the freeze workflow gets every fingerprint."""
    before = len(collector.errors)
    _unexpected(collector, folder, CONFIG_FILES)
    ctx = CheckContext()
    manifest = collector.item(folder / "manifest.yaml", "config_manifest", ctx)
    figures = collector.item(folder / "figures.yaml", "figures", ctx)
    if (
        not isinstance(manifest, ConfigManifest)
        or not isinstance(figures, ConfigFigures)
        or len(collector.errors) > before
    ):
        return None, False
    computed = fingerprint(manifest, [("figures", "figures", figures)])
    fingerprints[f"config/{name}"] = computed
    _check_frozen(collector, folder, manifest, computed)
    config = ConfigVersion(name=name, manifest=manifest, figures=figures, fingerprint=computed)
    return config, len(collector.errors) == before


def _item_files(collector: _Collector, folder: Path, what: str) -> list[Path]:
    if not folder.is_dir():
        # A file in the folder's place is named as such, not as missing (#289).
        found = "is a file; it must be a folder of <id>.yaml files"
        collector.add(folder, [found if folder.exists() else "missing"])
        return []
    files = []
    for path in sorted(folder.iterdir()):
        if _ignored(path):
            continue
        if path.is_file() and path.suffix == ".yaml":
            files.append(path)
        else:
            collector.add(path, [f"isn't {what} file (<id>.yaml)"])
    return files


def _optional_item_files(collector: _Collector, folder: Path, what: str) -> list[Path]:
    """`_item_files` for a folder a library may leave out: none when it isn't there, but a
    file in its place is an error, never skipped (#289)."""
    return _item_files(collector, folder, what) if folder.exists() else []


def _checked_items(
    collector: _Collector, kind: Kind, raws: dict[Path, Any], ctx: CheckContext
) -> list[Any]:
    """Each file through `check_item`; an item whose id isn't its file stem is left out."""
    items = []
    for path, raw in raws.items():
        if raw is None:
            if not collector.errors_for(path):
                collector.add(path, ["is empty"])
            continue
        checked, errors = check_item(kind, raw, ctx)
        collector.add(path, errors)
        if checked is not None:
            item: Any = checked  # an event or a text: both have an id
            item_id = item.id
            if item_id != path.stem:
                collector.add(path, [f"id: {item_id!r} doesn't match the file name {path.stem!r}"])
                continue
            items.append(item)
    return items


def _parsed(
    kind: Kind,
    raws: dict[Path, Any],
    model: type[Any] | tuple[type[Any], ...],
    effects: EffectHandlers,
) -> dict[str, Any]:
    """The schema pass: every item that parses, by id, for the reference checks; an
    event's effects typed, so the boomerang check sees the flags an opener sets."""
    parsed: dict[str, Any] = {}
    for raw in raws.values():
        item: Any
        item, _ = parse_item(kind, raw, effects)
        if isinstance(item, model):
            parsed.setdefault(item.id, item)
    return parsed


def _load_library(
    collector: _Collector,
    name: str,
    folder: Path,
    configs: dict[str, ConfigVersion],
    config_names: set[str],
    fingerprints: dict[str, str],
    effects: EffectHandlers,
) -> LibraryVersion | None:
    """The library, when it has no error (`collect_content` keeps it only when its config
    has none either). `configs` are the configs every file of which loaded and checked (a
    freeze mismatch allowed): the library is checked against its named one, and gets a
    fingerprint only with it."""
    before = len(collector.errors)
    _unexpected(collector, folder, LIBRARY_ENTRIES)
    empty = CheckContext(effects=effects)
    manifest = collector.item(folder / "manifest.yaml", "library_manifest", empty)
    if isinstance(manifest, LibraryManifest):
        named = version_key(manifest.config)
        is_test_library = bool((version_key(name) or (False, 0))[0])
        if named is not None and named[0] and not is_test_library:
            collector.add(
                folder / "manifest.yaml",
                [f"config: a library can't name a test config ({manifest.config!r})"],
            )
        elif manifest.config not in config_names:
            collector.add(
                folder / "manifest.yaml", [f"config: there is no config {manifest.config!r}"]
            )
    lists = collector.item(folder / "lists.yaml", "lists", empty)
    if not isinstance(lists, Lists):
        lists = None

    # The schema pass gives check_item the library's other items to check references.
    event_raws = {
        path: collector.read(path) for path in _item_files(collector, folder / "events", "an event")
    }
    texts_folder = folder / "texts"
    text_files = _item_files(collector, texts_folder, "a text")
    text_raws = {path: collector.read(path) for path in text_files}
    # Optional: a library with no room layers needs no `room/` (room_errors still wants a
    # state for every layer `lists.yaml` names).
    room_folder = folder / "room"
    room_files = _optional_item_files(collector, room_folder, "a room state")
    room_raws = {path: collector.read(path) for path in room_files}
    # Read when present (Story 5.1); a missing `messages/` still fails `message_errors`,
    # since every library needs the bank messages (Story 5.2).
    message_folder = folder / "messages"
    message_files = _optional_item_files(collector, message_folder, "a message")
    message_raws = {path: collector.read(path) for path in message_files}
    # Optional (Story 3.5): a library with no `expenses/` charges no unexpected expense.
    expense_folder = folder / "expenses"
    expense_files = _optional_item_files(collector, expense_folder, "an expense")
    expense_raws = {path: collector.read(path) for path in expense_files}
    # Optional (Story 5.4): a library with no `options/` has no open option to take.
    option_folder = folder / "options"
    option_files = _optional_item_files(collector, option_folder, "an open option")
    option_raws = {path: collector.read(path) for path in option_files}
    # Optional (Story 6.1): a library with no `activities/` has nothing to plan.
    activity_folder = folder / "activities"
    activity_files = _optional_item_files(collector, activity_folder, "an activity")
    activity_raws = {path: collector.read(path) for path in activity_files}
    config = configs.get(manifest.config) if isinstance(manifest, LibraryManifest) else None
    figures = config.figures if config is not None else None
    ctx = CheckContext(
        lists=lists,
        figures=figures,
        events=_parsed("event", event_raws, (Event, GiftEvent), effects),
        texts=_parsed("text", text_raws, TextItem, effects),
        effects=effects,
    )

    events: list[Event | GiftEvent] = _checked_items(collector, "event", event_raws, ctx)
    texts: list[TextItem] = _checked_items(collector, "text", text_raws, ctx)
    room: list[RoomState] = _checked_items(collector, "room", room_raws, ctx)
    messages: list[Message] = _checked_items(collector, "message", message_raws, ctx)
    expenses: list[Expense] = _checked_items(collector, "expense", expense_raws, ctx)
    options: list[OpenOption] = _checked_items(collector, "option", option_raws, ctx)
    activities: list[Activity] = _checked_items(collector, "activity", activity_raws, ctx)
    # Counted only when every event parsed, so a broken gift file isn't also "no gift".
    if (folder / "events").is_dir() and len(ctx.events) == len(event_raws):
        collector.add(folder / "events", gift_count_errors(ctx.events))
    if texts_folder.is_dir():
        collector.add(texts_folder, missing_text_keys(ctx.texts))
    # Story 9.3: «Om tallene» lists every disclosure once.
    if lists is not None:
        collector.add(folder / "lists.yaml", disclosure_group_errors(lists))
    # Checked only when every room state passed its own check, so a broken file or a
    # typo'd flag isn't also a gap in every combination, and a file in the folder's place
    # isn't also every layer without states (#289).
    if lists is not None and len(room) == len(room_raws) and not room_folder.is_file():
        collector.add(room_folder, room_errors({state.id: state for state in room}, lists))
    # Each folder's library rule runs only when every file of it parsed, so a broken file
    # isn't also a missing one, and not when a file stands in the folder's place, so that
    # isn't also every item missing (#289).
    message_parsed = _parsed("message", message_raws, Message, effects)
    messages_read = len(message_parsed) == len(message_raws) and not message_folder.is_file()
    if messages_read:
        collector.add(message_folder, message_errors(message_parsed))
        # Story 8.5: a car licence gift the config can give has its family message.
        if figures is not None:
            collector.add(message_folder, family_gift_errors(message_parsed, figures))
    option_parsed = _parsed("option", option_raws, OpenOption, effects)
    if len(option_parsed) == len(option_raws) and not option_folder.is_file():
        message_paths = {path.stem: path for path in message_files}
        for message_id, found in option_errors(option_parsed, message_parsed).items():
            collector.add(message_paths.get(message_id, message_folder), found)
    expense_parsed = _parsed("expense", expense_raws, Expense, effects)
    if len(expense_parsed) == len(expense_raws) and not expense_folder.is_file():
        collector.add(expense_folder, expense_errors(expense_parsed))
    activity_parsed = _parsed("activity", activity_raws, Activity, effects)
    if len(activity_parsed) == len(activity_raws) and not activity_folder.is_file():
        collector.add(activity_folder, activity_errors(activity_parsed))
        # Story 6.2: each invitation and its activity, once both folders parsed.
        if messages_read:
            collector.add(message_folder, invitation_errors(activity_parsed, message_parsed))

    if (
        not isinstance(manifest, LibraryManifest)
        or lists is None
        or config is None
        or len(collector.errors) > before
    ):
        return None
    events.sort(key=lambda event: event.id)
    texts.sort(key=lambda text: text.id)
    room.sort(key=lambda state: state.id)
    messages.sort(key=lambda message: message.id)
    expenses.sort(key=lambda expense: expense.id)
    options.sort(key=lambda option: option.id)
    activities.sort(key=lambda activity: activity.id)
    items: list[tuple[str, str, BaseModel]] = [("lists", "lists", lists)]
    items += [("event", event.id, event) for event in events]
    items += [("text", text.id, text) for text in texts]
    items += [("room", state.id, state) for state in room]
    items += [("message", message.id, message) for message in messages]
    items += [("expense", expense.id, expense) for expense in expenses]
    items += [("option", option.id, option) for option in options]
    items += [("activity", activity.id, activity) for activity in activities]
    computed = fingerprint(manifest, items)
    fingerprints[f"library/{name}"] = computed
    _check_frozen(collector, folder, manifest, computed)
    if manifest.frozen and not config.manifest.frozen:
        collector.add(
            folder / "manifest.yaml",
            [
                f"frozen: the library is frozen, but its config {manifest.config!r} isn't "
                "frozen; freeze the config in the same change, with its own fingerprint "
                "(AD-7, NFR-4)"
            ],
        )
    if len(collector.errors) > before:
        return None
    return LibraryVersion(
        name=name,
        manifest=manifest,
        lists=lists,
        events={event.id: event for event in events},
        texts={text.id: text for text in texts},
        room={state.id: state for state in room},
        messages={message.id: message for message in messages},
        expenses={expense.id: expense for expense in expenses},
        options={option.id: option for option in options},
        activities={activity.id: activity for activity in activities},
        fingerprint=computed,
    )


def collect_content(root: Path, effects: EffectHandlers) -> LoadResult:
    """Load every version under `root`, collecting every error instead of raising."""
    collector = _Collector(root)
    fingerprints: dict[str, str] = {}
    if not root.is_dir():
        collector.add(root, ["the content folder is missing"])
        return LoadResult(ContentSet(configs={}, libraries={}), collector.errors)
    _unexpected(collector, root, {"config", "library"})

    config_dirs = _version_dirs(collector, root / "config")
    # `checked`: every file loaded and checked, a freeze mismatch allowed (the libraries
    # are checked against these); `configs`: no error at all (the content set).
    checked: dict[str, ConfigVersion] = {}
    configs: dict[str, ConfigVersion] = {}
    for name, folder in config_dirs:
        config, clean = _load_config(collector, name, folder, fingerprints)
        if config is not None:
            checked[name] = config
            if clean:
                configs[name] = config

    config_names = {name for name, _ in config_dirs}
    library_dirs = _version_dirs(collector, root / "library")
    libraries: dict[str, LibraryVersion] = {}
    for name, folder in library_dirs:
        library = _load_library(
            collector, name, folder, checked, config_names, fingerprints, effects
        )
        if library is not None and library.manifest.config in configs:
            libraries[name] = library

    # A game needs a play version of each; test-vN folders don't count.
    for kind, dirs in (("config", config_dirs), ("library", library_dirs)):
        plays = [name for name, _ in dirs if not (version_key(name) or (True, 0))[0]]
        if (root / kind).is_dir() and not plays:
            collector.add(root / kind, ["has no play version (a vN folder)"])

    content = ContentSet(configs=configs, libraries=libraries)
    return LoadResult(content, collector.errors, fingerprints)


def load_content(root: Path, effects: EffectHandlers) -> ContentSet:
    """Every version under `root`, or `ContentLoadError` with every error."""
    result = collect_content(root, effects)
    if result.errors:
        raise ContentLoadError(result.errors)
    return result.content
