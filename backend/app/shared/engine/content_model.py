"""The content model (AD-7): game figures, fixed lists and events. Pure (AD-1).

`shared/content/` reads the YAML in `content/` into these models; the engine reads
them and nothing else. Every model forbids unknown keys and validates strictly, so
an amount is an `int` and never a float, a string or a bool. Rates and weights are
`Decimal`, read only from quoted strings (AD-6). A field typed `Text` is Norwegian
game text, and a `SourceText` names where a figure comes from; the fingerprint
leaves both out, so a text-only correction keeps a version's fingerprint (NFR-4).

The schema covers regular events, the fixed pengegave event (`type: gift`, Story 2.3),
`lists.yaml` with the avatar looks (Story 2.4) and the texts of kinds `start`, `avatar`,
`gift` and `result` (PRD addendum «Event schema», «Fixed lists», «Text schema»).
Crisis events, the card warning, activities, messages, open options, the other text
kinds, expenses and typed option effects come with the stories that use them.
"""

import re
import types
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Annotated, Any, Literal, Self, Union, get_args, get_origin

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)
from pydantic.fields import FieldInfo

# --- text markers -----------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class TextMarker:
    """Marks a text field. `game` texts fall under the year and month-name rule (AD-7)."""

    game: bool


Text = Annotated[str, TextMarker(game=True), StringConstraints(min_length=1)]
SourceText = Annotated[str, TextMarker(game=False), StringConstraints(min_length=1)]


def text_marker(field: FieldInfo) -> TextMarker | None:
    """The field's text marker, also through `Text | None`; None for a non-text field."""
    for item in field.metadata:
        if isinstance(item, TextMarker):
            return item
    annotation = field.annotation
    if get_origin(annotation) in (Union, types.UnionType):
        for arg in get_args(annotation):
            for item in getattr(arg, "__metadata__", ()):
                if isinstance(item, TextMarker):
                    return item
    return None


# --- exact numbers ------------------------------------------------------------------


def _decimal_from_string(value: Any) -> Any:
    """Rates and weights are written as quoted strings; a float never becomes one (AD-6)."""
    if isinstance(value, Decimal):
        return value
    if not isinstance(value, str):
        raise ValueError('write a rate or weight as a quoted string, such as "0.40"')
    try:
        result = Decimal(value)
    except ArithmeticError:
        raise ValueError(f"{value!r} is not a decimal number") from None
    if not result.is_finite():
        raise ValueError(f"{value!r} is not a finite decimal number")
    return result


Rate = Annotated[Decimal, BeforeValidator(_decimal_from_string)]


class ContentModel(BaseModel):
    """Strict, frozen and closed: unknown keys and coerced types fail."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)


# --- names --------------------------------------------------------------------------

Name = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]*$")]
EventId = Annotated[str, StringConstraints(pattern=r"^E-[0-9]{3,}$")]
TextId = Annotated[str, StringConstraints(pattern=r"^T-[0-9]{3,}$")]
# A text's key: a name, or a name and a sub-name (`goal_name.save_big`).
# The part after the dot may hold a hyphen between word characters, so a key can name a
# look id (`look_name.look-1`); never a leading, trailing or doubled hyphen.
TextKey = Annotated[
    str,
    StringConstraints(pattern=r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*(-[a-z0-9_]+)*)?$"),
]
Lk20Code = Annotated[str, StringConstraints(pattern=r"^([A-Z]{3}[0-9]{2}-[0-9]{2}|none)$")]
NO_LK20 = "none"

MIN_AGE_MONTHS = 15 * 12
MAX_AGE_MONTHS = 19 * 12 + 11
_AGE = re.compile(r"^([0-9]{1,2})y([0-9]{1,2})m$")


def _unique(values: list[str], what: str) -> None:
    seen: set[str] = set()
    for value in values:
        if value in seen:
            raise ValueError(f"{what} {value!r} is listed twice")
        seen.add(value)


# --- config -------------------------------------------------------------------------

FigureStatus = Literal["sourced", "assumption", "tuning", "partly_sourced", "settled"]
LifeGoal = Literal["save_big", "debt_free", "experience"]
# The six avatar looks (FR-10): each names a token pair in DESIGN (`scene-look-N-hoodie`,
# `scene-look-N-shade`), so content can't name a look the scene has no colours for.
LookId = Literal["look-1", "look-2", "look-3", "look-4", "look-5", "look-6"]
DEFAULT_LOOK: LookId = "look-1"


class Figure[T](ContentModel):
    """One game figure with its Rule Set v1 parameter row, source and date (AD-7)."""

    value: T
    rule_set_row: SourceText
    source: SourceText
    seen: date
    status: FigureStatus


class WellbeingWeights(ContentModel):
    """Rule 12's weights for one life goal: calm (100 − stress), free time, social life."""

    calm: Rate
    free_time: Rate
    social: Rate

    @model_validator(mode="after")
    def _adds_up_to_one(self) -> Self:
        if self.calm + self.free_time + self.social != 1:
            raise ValueError("the three weights must add up to 1")
        if min(self.calm, self.free_time, self.social) < 0:
            raise ValueError("a weight can't be negative")
        return self


class ConfigFigures(ContentModel):
    """`content/config/vN/figures.yaml`. Every field is required: no figure has a default."""

    # Calendar and months (rule 11, FR-46a).
    start_year: Figure[int]
    active_months: Figure[list[int]]
    # Pengegave (FR-11).
    pengegave_min: Figure[int]
    pengegave_max: Figure[int]
    pengegave_step: Figure[int]
    # Wellbeing (rule 12, FR-33).
    wellbeing_start_stress: Figure[int]
    wellbeing_start_social: Figure[int]
    wellbeing_weights: Figure[dict[LifeGoal, WellbeingWeights]]
    wellbeing_threshold: Figure[int]
    wellbeing_band_offset: Figure[int]
    # Prices the starter events cite.
    price_music_streaming: Figure[int]
    price_video_streaming: Figure[int]
    price_canteen_lunch: Figure[int]
    price_phone_screen: Figure[int]
    price_gym_month: Figure[int]
    price_gym_month_no_binding: Figure[int]
    price_arena_concert: Figure[int]
    price_festival_day: Figure[int]
    price_festival_pass: Figure[int]
    price_cinema: Figure[int]
    price_bowling: Figure[int]
    price_shopping_trip: Figure[int]
    # Prices the pengegave's purchases cite (FR-11, Story 2.3).
    price_phone_new: Figure[int]
    price_phone_newest: Figure[int]
    price_clothes_wardrobe: Figure[int]
    price_language_trip: Figure[int]
    price_gaming_pc: Figure[int]
    # Life goals (rule 13, FR-9): each goal's target.
    goal_target_save_big: Figure[int]
    goal_buffer_debt_free: Figure[int]
    experience_price: Figure[int]
    # The content check's minimums (FR-17, FR-58).
    check_min_regular_events: Figure[int]
    check_min_events_per_year: Figure[int]
    check_min_boomerang_pairs: Figure[int]

    @model_validator(mode="after")
    def _in_range(self) -> Self:
        months = self.active_months.value
        if not months or months != sorted(set(months)) or not all(1 <= m <= 12 for m in months):
            raise ValueError("active_months must be distinct calendar months 1-12, in order")
        # Never more than two quiet months in a row, also over the turn of the year (FR-46).
        gaps = [b - a - 1 for a, b in zip(months, [*months[1:], months[0] + 12], strict=True)]
        if max(gaps) > 2:
            raise ValueError("active_months leave more than two quiet months in a row")
        if self.start_year.value < 1:
            raise ValueError("start_year must be 1 or more")
        low, high, step = (
            self.pengegave_min.value,
            self.pengegave_max.value,
            self.pengegave_step.value,
        )
        if not (0 < low <= high) or step <= 0 or (high - low) % step:
            raise ValueError("the pengegave needs 0 < min <= max and a step that divides max − min")
        for name in ("wellbeing_start_stress", "wellbeing_start_social", "wellbeing_threshold"):
            if not 0 <= getattr(self, name).value <= 100:
                raise ValueError(f"{name} must be 0-100")
        offset = self.wellbeing_band_offset.value
        if offset < 1 or self.wellbeing_threshold.value + offset > 100:
            raise ValueError("wellbeing_band_offset must be >= 1, and threshold + offset <= 100")
        for name in ("goal_target_save_big", "goal_buffer_debt_free", "experience_price"):
            if getattr(self, name).value < 1:
                raise ValueError(f"{name} must be 1 or more")
        if set(self.wellbeing_weights.value) != set(get_args(LifeGoal)):
            raise ValueError("wellbeing_weights needs one entry per life goal")
        for name, figure in self:
            if name.startswith("price_") and figure.value < 0:
                raise ValueError(f"{name} can't be negative")
            if name.startswith("check_min_") and figure.value < 1:
                raise ValueError(f"{name} must be 1 or more")
        return self


class ConfigManifest(ContentModel):
    """`content/config/vN/manifest.yaml`."""

    frozen: bool
    fingerprint: str | None = None


# --- library ------------------------------------------------------------------------


class LibraryManifest(ContentModel):
    """`content/library/vN/manifest.yaml`: the config version it is built for (AD-7)."""

    config: Annotated[str, StringConstraints(pattern=r"^(test-)?v[1-9][0-9]*$")]
    frozen: bool
    fingerprint: str | None = None


SenderKind = Literal["friend", "family", "employer", "bank"]


class ListedFlag(ContentModel):
    name: Name
    # A derived flag mirrors a typed fact; content may require or block it, never set it (AD-16).
    derived: bool


class ListedSender(ContentModel):
    id: Name
    kind: SenderKind
    # The fictional name the phone shows.
    name: Text


class Lists(ContentModel):
    """`lists.yaml`: the names every schema refers to (PRD addendum «Fixed lists»)."""

    flags: list[ListedFlag]
    mechanisms: list[Name]
    senders: list[ListedSender]
    lk20_codes: list[Lk20Code]
    placeholders: list[Name]
    # The avatar picker's looks, in the order surface 06 shows them (FR-10, Story 2.4).
    looks: list[LookId]

    @model_validator(mode="after")
    def _no_duplicates(self) -> Self:
        _unique([f.name for f in self.flags], "flag")
        _unique(list(self.looks), "look")
        if DEFAULT_LOOK not in self.looks:
            raise ValueError(f"looks must hold the default look {DEFAULT_LOOK!r}")
        _unique(self.mechanisms, "mechanism")
        _unique([s.id for s in self.senders], "sender")
        _unique(self.lk20_codes, "LK20 code")
        _unique(self.placeholders, "placeholder")
        if NO_LK20 in self.lk20_codes:
            raise ValueError(f"{NO_LK20!r} isn't a code; events write it without listing it")
        return self

    @property
    def flag_names(self) -> set[str]:
        return {f.name for f in self.flags}

    @property
    def derived_flags(self) -> set[str]:
        return {f.name for f in self.flags if f.derived}


def age_months(age: str) -> int:
    """`"16y3m"` as months of age (195)."""
    match = _AGE.match(age)
    if match is None:
        raise ValueError(f"{age!r} is not an age like 15y0m")
    years, months = int(match.group(1)), int(match.group(2))
    if months > 11:
        raise ValueError(f"{age!r} has more than 11 months")
    return years * 12 + months


class AgeRange(ContentModel):
    """From and to as `"15y0m"` strings, within 15y0m-19y11m, from <= to."""

    from_: str = Field(alias="from")
    to: str

    @model_validator(mode="after")
    def _within_the_game(self) -> Self:
        low, high = age_months(self.from_), age_months(self.to)
        if not all(MIN_AGE_MONTHS <= age <= MAX_AGE_MONTHS for age in (low, high)):
            raise ValueError("an age range must lie within 15y0m-19y11m")
        if low > high:
            raise ValueError("an age range needs from <= to")
        return self

    @property
    def from_months(self) -> int:
        return age_months(self.from_)

    @property
    def to_months(self) -> int:
        return age_months(self.to)

    def covers_year(self, age: int) -> bool:
        """True when the range covers the whole year the player is `age` (from Ny0m to Ny11m)."""
        return self.from_months <= age * 12 and self.to_months >= age * 12 + 11


class Sender(ContentModel):
    """Who an event comes from, and the text of its copy in the phone (FR-54)."""

    id: Name
    text: Text


class DelayRange(ContentModel):
    min: int
    max: int

    @model_validator(mode="after")
    def _within_limits(self) -> Self:
        if not 2 <= self.min <= self.max <= 12:
            raise ValueError("a boomerang delay needs 2 <= min <= max <= 12")
        return self


class Boomerang(ContentModel):
    """A pair id and a role. The opener has the delay range in months."""

    pair: Name
    role: Literal["opener", "follow_up"]
    delay: DelayRange | None = None

    @model_validator(mode="after")
    def _delay_on_the_opener(self) -> Self:
        if self.role == "opener" and self.delay is None:
            raise ValueError("a boomerang opener needs a delay")
        if self.role == "follow_up" and self.delay is not None:
            raise ValueError("only the opener has a delay")
        return self


class SourceRef(ContentModel):
    """A parameter key in the named config, or a citation with the date it was seen."""

    param: Name | None = None
    citation: SourceText | None = None
    seen: date | None = None

    @model_validator(mode="after")
    def _one_form(self) -> Self:
        if self.param is not None:
            if self.citation is not None or self.seen is not None:
                raise ValueError("a source is a param, or a citation with seen, not both")
        elif self.citation is None or self.seen is None:
            raise ValueError("a source needs a param, or a citation and seen")
        return self


class FlagChange(ContentModel):
    """A flag an option sets or clears, with the text that tells the player (FR-35)."""

    flag: Name
    text: Text


WELLBEING_LIMIT = 20
Effect = Annotated[int, Field(ge=-WELLBEING_LIMIT, le=WELLBEING_LIMIT)]


class Option(ContentModel):
    text: Text
    # Whole kroner: negative is a cost, positive is money in (AD-6).
    money: int
    monthly_cost: int = Field(default=0, ge=0)
    card_payable: bool = False
    binding_months: int = Field(default=0, ge=0)
    # Every option states its wellbeing effect (FR-17): no default.
    stress: Effect
    social: Effect
    flags_set: list[FlagChange] = []
    flags_cleared: list[FlagChange] = []
    tip: Text | None = None
    ending_text: Text | None = None

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if self.binding_months and not self.monthly_cost:
            raise ValueError("a binding period needs a monthly cost")
        if self.card_payable and self.money >= 0 and not self.monthly_cost:
            raise ValueError("card_payable needs a cost")
        set_names = {c.flag for c in self.flags_set}
        cleared = {c.flag for c in self.flags_cleared}
        if set_names & cleared:
            raise ValueError("an option can't both set and clear a flag")
        _unique([c.flag for c in self.flags_set], "set flag")
        _unique([c.flag for c in self.flags_cleared], "cleared flag")
        return self

    @property
    def is_free(self) -> bool:
        """No cost: no money out and no monthly cost (Story 2.5 can refine this)."""
        return self.money >= 0 and self.monthly_cost == 0

    @property
    def has_amount(self) -> bool:
        return self.money != 0 or self.monthly_cost != 0


class Event(ContentModel):
    """A regular event (PRD addendum «Event schema»)."""

    id: EventId
    version: int = Field(ge=1)
    type: Literal["regular"]
    title: Text
    text: Text
    mechanisms: list[Name] = Field(min_length=1)
    age: AgeRange
    requires_flags: list[Name] = []
    blocks_flags: list[Name] = []
    sender: Sender | None = None
    boomerang: Boomerang | None = None
    teaching_point: Text
    lk20: list[Lk20Code] = Field(min_length=1)
    source: list[SourceRef] = []
    options: list[Option] = Field(min_length=2, max_length=4)

    @model_validator(mode="after")
    def _rules(self) -> Self:
        _unique(self.mechanisms, "mechanism")
        _unique(self.requires_flags, "required flag")
        _unique(self.blocks_flags, "blocking flag")
        _unique(self.lk20, "LK20 code")
        if set(self.requires_flags) & set(self.blocks_flags):
            raise ValueError("a flag can't be both required and blocking")
        if NO_LK20 in self.lk20 and len(self.lk20) > 1:
            raise ValueError(f"lk20 is {NO_LK20!r} alone or a list of codes")
        if not any(option.is_free for option in self.options):
            raise ValueError("a regular event needs an option with no cost (FR-17)")
        if any(option.has_amount for option in self.options) and not self.source:
            raise ValueError("an event with amounts needs a source for them")
        return self

    @property
    def is_follow_up(self) -> bool:
        return self.boomerang is not None and self.boomerang.role == "follow_up"

    @property
    def flags_set(self) -> set[str]:
        return {change.flag for option in self.options for change in option.flags_set}


# The longest nickname (FR-1), and so the longest marker the mirror must fit.
MARKER_MAX_LENGTH = 16


class GiftOption(ContentModel):
    """One candidate answer to the pengegave (FR-11, AG-25).

    Either a save option, with whole-number shares of the drawn gift (`save_pct` to
    savings, `spend_pct` spent, the rest stays in the current account), or a purchase,
    with a fixed `price` from a config figure and the gift range it is shown for. One
    eligibility check in `life` decides which candidates a player sees.
    """

    text: Text
    save_pct: int = Field(default=0, ge=0, le=100)
    spend_pct: int = Field(default=0, ge=0, le=100)
    price: int | None = Field(default=None, ge=1)
    shown_from: int | None = None
    shown_to: int | None = None
    # Stored on the choice record; applied from Story 2.7 and never shown before (AD-13).
    stress: Effect
    social: Effect
    # The result's heading, and the Kalam word on the mirror (never an amount). The marker
    # is at most as long as a nickname, so it fits the mirror's 27 % box in two lines.
    result: Text
    marker: Text = Field(max_length=MARKER_MAX_LENGTH)
    tip: Text | None = None

    @model_validator(mode="after")
    def _one_kind(self) -> Self:
        purchase = (self.price, self.shown_from, self.shown_to)
        if all(value is None for value in purchase):
            if not 1 <= self.save_pct + self.spend_pct <= 100:
                raise ValueError("a save option's save_pct + spend_pct must be 1-100")
            return self
        if any(value is None for value in purchase):
            raise ValueError("a purchase needs price, shown_from and shown_to")
        if self.save_pct or self.spend_pct:
            raise ValueError("an option is a save option (shares) or a purchase (price), not both")
        assert self.shown_from is not None and self.shown_to is not None
        if self.shown_from > self.shown_to:
            raise ValueError("a purchase needs shown_from <= shown_to")
        return self

    @property
    def is_purchase(self) -> bool:
        return self.price is not None

    def shown_for(self, amount: int) -> bool:
        """Save options are always shown; a purchase only for a gift in its range."""
        if self.shown_from is None or self.shown_to is None:
            return True
        return self.shown_from <= amount <= self.shown_to

    def eligible_for(self, amount: int) -> bool:
        """The one eligibility rule: shown for the gift, and the gift covers it."""
        saved, spent = self.split(amount)
        return self.shown_for(amount) and saved + spent <= amount

    def split(self, amount: int) -> tuple[int, int]:
        """(saved, spent) for a gift of `amount`; shares are rounded down."""
        if self.price is not None:
            return 0, self.price
        return amount * self.save_pct // 100, amount * self.spend_pct // 100


GIFT_MIN_SHOWN = 2
GIFT_MAX_SHOWN = 4


class GiftEvent(ContentModel):
    """The fixed pengegave event, the only event every playthrough shares (FR-11).

    `title` is the question and `text` the heading (`{amount}` is the drawn gift). It has
    no age, sender, boomerang or flags. How many options each amount shows (2-4) is the
    content check's, because it needs the config's pengegave range.
    """

    id: EventId
    version: int = Field(ge=1)
    type: Literal["gift"]
    title: Text
    text: Text
    mechanisms: list[Name] = Field(min_length=1)
    teaching_point: Text
    lk20: list[Lk20Code] = Field(min_length=1)
    source: list[SourceRef] = []
    options: list[GiftOption] = Field(min_length=2, max_length=8)

    @model_validator(mode="after")
    def _rules(self) -> Self:
        _unique(self.mechanisms, "mechanism")
        _unique(self.lk20, "LK20 code")
        if NO_LK20 in self.lk20 and len(self.lk20) > 1:
            raise ValueError(f"lk20 is {NO_LK20!r} alone or a list of codes")
        if any(option.is_purchase for option in self.options) and not self.source:
            raise ValueError("a gift event with purchases needs a source for their prices")
        return self


AnyEvent = Annotated[Event | GiftEvent, Field(discriminator="type")]


TextKind = Literal["start", "avatar", "gift", "result"]
# Every key the engine asks for, by kind; the loader fails a library that lacks one.
REQUIRED_TEXT_KEYS: dict[str, tuple[str, ...]] = {
    "start": (
        "heading",
        "question",
        *(f"goal_name.{goal}" for goal in get_args(LifeGoal)),
        *(f"goal_meaning.{goal}" for goal in get_args(LifeGoal)),
    ),
    # Surface 06: the heading, the mirror's text alternative and each look's name.
    "avatar": (
        "heading",
        "scene_alt",
        *(f"look_name.{look}" for look in get_args(LookId)),
    ),
    # Surface 07: an all-saved option's amount, and the mirror's text alternative.
    "gift": ("option_saved", "scene_alt"),
    # Surface 13: the chips, the outcome lines and the mirror's text alternative.
    "result": (
        "chip.saved",
        "chip.spent",
        "outcome.current",
        "outcome.savings",
        "outcome.room_same",
        "scene_alt",
    ),
}
# The placeholders a kind may use: the ones its view fills in (AD-13).
TEXT_KIND_PLACEHOLDERS: dict[str, frozenset[str]] = {
    "start": frozenset({"nickname"}),
    "avatar": frozenset({"nickname"}),
    "gift": frozenset({"amount", "nickname"}),
    "result": frozenset({"amount", "before", "after", "marker"}),
}
# Keys whose view fills fewer placeholders than their kind: each uses only its own.
TEXT_KEY_PLACEHOLDERS: dict[tuple[str, str], frozenset[str]] = {
    ("avatar", "heading"): frozenset(),
    ("avatar", "scene_alt"): frozenset({"nickname"}),
    **{("avatar", f"look_name.{look}"): frozenset() for look in get_args(LookId)},
    ("gift", "option_saved"): frozenset({"amount"}),
    ("gift", "scene_alt"): frozenset({"nickname"}),
    ("result", "chip.saved"): frozenset({"amount"}),
    ("result", "chip.spent"): frozenset({"amount"}),
    ("result", "outcome.current"): frozenset({"before", "after"}),
    ("result", "outcome.savings"): frozenset({"before", "after"}),
    ("result", "outcome.room_same"): frozenset(),
    ("result", "scene_alt"): frozenset({"marker"}),
}


def allowed_placeholders(kind: str, key: str) -> frozenset[str]:
    """The placeholders a text of (kind, key) may use."""
    return TEXT_KEY_PLACEHOLDERS.get((kind, key), TEXT_KIND_PLACEHOLDERS.get(kind, frozenset()))


class TextItem(ContentModel):
    """One text in `texts/` (PRD addendum «Text schema»). `Text` is the string type, so
    the item is a `TextItem`."""

    id: TextId
    version: int = Field(ge=1)
    kind: TextKind
    key: TextKey
    placeholders: list[Name] = []
    text: Text

    @model_validator(mode="after")
    def _no_duplicates(self) -> Self:
        _unique(self.placeholders, "placeholder")
        return self


# --- loaded versions ----------------------------------------------------------------

_VERSION = re.compile(r"^(test-)?v([1-9][0-9]*)$")


def version_key(name: str) -> tuple[bool, int] | None:
    """`v3` → (False, 3), `test-v1` → (True, 1); None for any other folder name.

    Versions are ordered by the integer after `v`, and a `test-vN` is never a candidate.
    """
    match = _VERSION.match(name)
    if match is None:
        return None
    return match.group(1) is not None, int(match.group(2))


class ContentIdMissing(Exception):
    """A state references an id its pinned version doesn't have (#123).

    The API answers `500 internal_error`, and the access middleware logs the id and
    the command that clears the game data. Never a bare `KeyError`.
    """

    COMMAND = "python -m app.cli clear-game-data"

    def __init__(self, kind: str, id: str, version: str) -> None:
        super().__init__(
            f"{kind} {id} is not in library {version}; clear the game data with {self.COMMAND}"
        )
        self.kind = kind
        self.id = id
        self.version = version


class _Loaded(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ConfigVersion(_Loaded):
    name: str
    manifest: ConfigManifest
    figures: ConfigFigures
    fingerprint: str


class LibraryVersion(_Loaded):
    name: str
    manifest: LibraryManifest
    lists: Lists
    # Keyed and ordered by content id (AD-6); exactly one is the gift event.
    events: dict[str, AnyEvent]
    texts: dict[str, TextItem]
    fingerprint: str

    @model_validator(mode="after")
    def _sorted_by_id(self) -> Self:
        for kind, items in (("events", self.events), ("texts", self.texts)):
            if list(items) != sorted(items):
                raise ValueError(f"{kind} must be ordered by id")
            if any(key != item.id for key, item in items.items()):
                raise ValueError(f"{kind} must be keyed by their id")
        return self

    def text(self, kind: str, key: str) -> TextItem:
        """The one lookup for a text; a missing (kind, key) is `ContentIdMissing`."""
        for item in self.texts.values():
            if item.kind == kind and item.key == key:
                return item
        raise ContentIdMissing("text", f"{kind}:{key}", self.name)

    def event(self, id: str) -> Event | GiftEvent:
        """The one lookup for an event id; a missing id is `ContentIdMissing`."""
        event = self.events.get(id)
        if event is None:
            raise ContentIdMissing("event", id, self.name)
        return event

    def gift_event(self) -> GiftEvent:
        """The pengegave event; any count other than one is `ContentIdMissing`."""
        gifts = [event for event in self.events.values() if isinstance(event, GiftEvent)]
        if len(gifts) != 1:
            raise ContentIdMissing("event", "type: gift", self.name)
        return gifts[0]

    @property
    def regular_events(self) -> list[Event]:
        """The regular events in id order; the gift event is never one of them."""
        return [event for event in self.events.values() if isinstance(event, Event)]


class ContentSet(_Loaded):
    """Every config and library version, each ordered by version (AD-7)."""

    configs: dict[str, ConfigVersion]
    libraries: dict[str, LibraryVersion]

    @property
    def candidate_libraries(self) -> list[LibraryVersion]:
        """The play libraries a playthrough could pin, oldest first; never a `test-vN`."""
        play = [
            (key[1], library)
            for name, library in self.libraries.items()
            if (key := version_key(name)) is not None and not key[0]
        ]
        return [library for _, library in sorted(play, key=lambda pair: pair[0])]
