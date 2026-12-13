"""The `life` slice's view parts (AD-13): `start`, `life`, `avatar`, `gift`, `event` and
`wellbeing`. Pure.

Every text comes from the library (`texts/` of kinds `start`, `avatar`, `gift`, `event`
and `wellbeing`, the looks in `lists.yaml`, the gift event and the month's event), and
every amount is formatted by the engine's `format_kroner`; the frontend never computes or
formats an amount. The nickname is filled in here, at view time. No part carries an
option's wellbeing effect before the pick (FR-13, AD-13).

The `wellbeing` part (Story 2.7, FR-33, UX-DR13) is the hub's tile: the open month's
rule 12 result from `shared/engine/wellbeing.py`, the choices made so far included,
computed on the live state and never stored; a completed life shows month 60's stored
figures. Each figure carries its band from the engine's one band function and its word,
so the frontend never computes or bands a figure.

Story 6.2: while the view has an after-the-plan copy (`ViewContext.after_plan`, the open
month's planned activities applied and the kernel's wellbeing step run on it), the tile
reads the copy's stored month and usual values, one path with the step continue runs.
Stress and social life carry «Vanligvis 50» (`usual_text`) when the month's value differs
from the usual one, which activities never change (rule 12). A completed life shows none.
"""

from collections.abc import Callable
from typing import Literal, get_args

from pydantic import BaseModel

from app.features.life.engine.effects import MoneyParams, accounts_first, for_event
from app.features.life.engine.event import month_event
from app.features.life.engine.gift import eligible_gift_options
from app.features.life.engine.section import LifeSection
from app.shared.engine.content_model import ConfigFigures, LibraryVersion, LifeGoal, Option
from app.shared.engine.context import ViewContext
from app.shared.engine.effects import (
    handler_for,
    option_cost,
    option_possible,
    own_action,
    typed_params,
)
from app.shared.engine.format import format_kroner, render
from app.shared.engine.goals import debt as total_debt
from app.shared.engine.ledger import LedgerSection, card_use, missing_for_choice
from app.shared.engine.state import LAST_MONTH, GameCore, section
from app.shared.engine.view import SceneView
from app.shared.engine.wellbeing import (
    Band,
    WellbeingSection,
    average_from_19,
    band,
    month_figures,
    stored_month,
)

TEXT_KIND = "start"
AVATAR_TEXTS = "avatar"
GIFT_TEXTS = "gift"
EVENT_TEXTS = "event"
WELLBEING_TEXTS = "wellbeing"
# The look the scene shows while none is stored (FR-10): before the look step, and in a
# playthrough from before Story 2.4 that is past the gift.
DEFAULT_LOOK = "look-1"
# Under a bar when the month's plan moves the part from its usual value (UX-DR13, Story 6.2).
USUAL_TEXT = "Vanligvis {value}"

# Each goal's target figure (rule 13): the amount shown on its card.
GOAL_TARGETS: dict[LifeGoal, Callable[[ConfigFigures], int]] = {
    "save_big": lambda figures: figures.goal_target_save_big.value,
    "debt_free": lambda figures: figures.goal_buffer_debt_free.value,
    "experience": lambda figures: figures.experience_price.value,
}


class StartGoal(BaseModel):
    id: LifeGoal
    name: str
    # Raw kroner, for comparisons only; the UI shows `target_text`.
    target: int
    target_text: str
    meaning: str


class StartPart(BaseModel):
    """The start screens' texts and figures, from the versions a start would pin now."""

    heading: str
    question: str
    # In the order `LifeGoal` declares them (save_big, debt_free, experience), as the mockup shows.
    goals: list[StartGoal]
    # Sent back with the start action; a mismatch is `409 game_changed`.
    library_version: str


class LifeGoalView(BaseModel):
    id: LifeGoal
    name: str


class LifePart(BaseModel):
    goal: LifeGoalView | None
    # The stored look, or `look-1` until one is (the scene's hoodie, FR-10).
    look: str


class LookView(BaseModel):
    # Sent back with `avatar_choice`; the frontend maps it to DESIGN's `scene-look-N-*`.
    id: str
    # The spoken name, «Blå genser», shown under the swatches.
    name: str


class AvatarPart(BaseModel):
    """Surface 06: the six preset looks (FR-10)."""

    # «Hvordan ser du ut?».
    heading: str
    scene: SceneView
    # The six looks, in `lists.yaml` order.
    looks: list[LookView]
    # The look the step starts on: the default look until one is stored.
    selected: str


class GiftOptionView(BaseModel):
    # The index in the gift event's options, sent back with `gift_choice`.
    option: int
    text: str
    # Raw signed kroner (−spent, or saved when nothing is spent); the UI shows `amount_text`.
    amount: int
    amount_text: str


class GiftPart(BaseModel):
    """Surface 07: the drawn gift and the options it shows (FR-11)."""

    amount: int
    # «Du har fått 18 500 kr».
    heading: str
    # «Hva gjør du med pengegaven?».
    question: str
    scene: SceneView
    # Only the eligible options, in content order.
    options: list[GiftOptionView]


FactKey = Literal["current", "savings", "debt", "fixed"]


class EventFactView(BaseModel):
    """One of surface 12's four facts: what the player has before choosing."""

    key: FactKey
    # «Brukskonto».
    label: str
    # Raw signed kroner, for comparisons only; the UI shows `text`.
    amount: int
    text: str


class EventOptionView(BaseModel):
    # The index in the event's options, sent back with `event_choice`.
    option: int
    text: str
    # Raw signed kroner the option shows: its one-off amount, else its monthly cost.
    amount: int
    # «−2 500 kr», «−139 kr i mnd.» or «0 kr».
    amount_text: str
    # Not possible now: aria-disabled, and sending it anyway is `invalid_option`.
    locked: bool
    # «Mangler 2 500 kr» when the current account and savings together can't cover the
    # cost (`ledger.missing_for_choice`, Story 3.4), else null.
    missing_text: str | None
    # The action that answers this option in place of `event_choice` (Story 7.4: family
    # help is asked with `ask_family{option}`), else null.
    action: Literal["ask_family"] | None = None


class EventPart(BaseModel):
    """Surface 12: the month's event, what the player has, and the options (FR-13)."""

    # The stored event's id; the frontend keys the gate on it.
    event_id: str
    # The event's title, for the page title.
    title: str
    # «Hva gjør du?».
    heading: str
    text: str
    scene: SceneView
    # Brukskonto, Sparekonto, Gjeld and Faste utgifter, in that order.
    facts: list[EventFactView]
    # Every option in content order, locked ones included.
    options: list[EventOptionView]


class _Kept(dict[str, str]):
    """Fills the placeholders it has and leaves any other as written."""

    def __missing__(self, key: str) -> str:
        return "{" + key + "}"


def _text(library: LibraryVersion, key: str, nickname: str) -> str:
    return render(library.text(TEXT_KIND, key).text, {"nickname": nickname})


def build_start(vctx: ViewContext) -> StartPart | None:
    """Null while a life is active (no start versions are passed then)."""
    library, config = vctx.start_content, vctx.start_config
    if library is None or config is None:
        return None
    goals = []
    for goal in get_args(LifeGoal):
        target = GOAL_TARGETS[goal](config.figures)
        goals.append(
            StartGoal(
                id=goal,
                name=_text(library, f"goal_name.{goal}", vctx.nickname),
                target=target,
                target_text=format_kroner(target),
                meaning=_text(library, f"goal_meaning.{goal}", vctx.nickname),
            )
        )
    return StartPart(
        heading=_text(library, "heading", vctx.nickname),
        question=_text(library, "question", vctx.nickname),
        goals=goals,
        library_version=library.name,
    )


def build_life(vctx: ViewContext) -> LifePart:
    """The chosen goal with its name from the pinned library, null with no life; and
    the stored look, or the default look."""
    if vctx.state is None or vctx.content is None:
        return LifePart(goal=None, look=DEFAULT_LOOK)
    life = section(vctx.state, LifeSection)
    look = life.look or DEFAULT_LOOK
    if life.life_goal is None:
        return LifePart(goal=None, look=look)
    name = _text(vctx.content, f"goal_name.{life.life_goal}", vctx.nickname)
    return LifePart(goal=LifeGoalView(id=life.life_goal, name=name), look=look)


def build_avatar(vctx: ViewContext) -> AvatarPart | None:
    """Non-null only while `pending` is `setup_avatar`."""
    if vctx.pending != "setup_avatar" or vctx.state is None or vctx.content is None:
        return None
    library = vctx.content
    params = {"nickname": vctx.nickname}
    return AvatarPart(
        heading=render(library.text(AVATAR_TEXTS, "heading").text, {}),
        scene=SceneView(
            alt=render(library.text(AVATAR_TEXTS, "scene_alt").text, params),
            marker=vctx.nickname,
        ),
        looks=[LookView(id=look.id, name=look.name) for look in library.lists.looks],
        selected=section(vctx.state, LifeSection).look or DEFAULT_LOOK,
    )


def build_gift(vctx: ViewContext) -> GiftPart | None:
    """Non-null only while `pending` is `setup_gift`."""
    if vctx.pending != "setup_gift" or vctx.state is None or vctx.content is None:
        return None
    amount = section(vctx.state, LifeSection).gift_amount
    if amount is None:
        return None
    library = vctx.content
    event = library.gift_event()
    options = []
    for index in eligible_gift_options(event, amount):
        option = event.options[index]
        saved, spent = option.split(amount)
        if spent:
            value, text = -spent, format_kroner(-spent)
        else:
            saved_text = library.text(GIFT_TEXTS, "option_saved").text
            value, text = saved, render(saved_text, {"amount": format_kroner(saved)})
        options.append(
            GiftOptionView(option=index, text=option.text, amount=value, amount_text=text)
        )
    alt = render(library.text(GIFT_TEXTS, "scene_alt").text, {"nickname": vctx.nickname})
    return GiftPart(
        amount=amount,
        heading=render(event.text, {"amount": format_kroner(amount)}),
        question=render(event.title, {}),
        scene=SceneView(alt=alt, marker=vctx.nickname),
        options=options,
    )


def _event_text(library: LibraryVersion, key: str, params: dict[str, str] | None = None) -> str:
    return render(library.text(EVENT_TEXTS, key).text, params or {})


def _option_view(vctx: ViewContext, index: int, option: Option) -> EventOptionView:
    assert vctx.state is not None and vctx.content is not None
    library = vctx.content
    refs = option.effects
    params = [typed_params(handler_for(vctx.effects, ref), ref) for ref in refs]
    money = sum(effect.money() for effect in params)
    monthly = sum(effect.monthly_cost() for effect in params)
    per_month = _event_text(library, "per_month", {"amount": format_kroner(-monthly)})
    if money and monthly:
        amount, text = money, f"{format_kroner(money)}, {per_month}"
    elif monthly:
        amount, text = -monthly, per_month
    else:
        amount, text = money, format_kroner(money)
    # #541: the event's own options, so family's money for it is paid first, as in
    # `event_choice`.
    event_ctx = for_event(vctx)
    locked = not option_possible(vctx.state, refs, vctx.effects, event_ctx)
    # The same ledger function, with the same card, the `money` effect's `possible`
    # reads (#123; the card for a card-payable cost while card use is on, Story 7.2; and
    # family's money for the event first, #541).
    payable = [e for e in params if isinstance(e, MoneyParams) and e.card_payable]
    card = card_use(vctx.facts) if payable else None
    first = accounts_first(payable[0], event_ctx) if payable else 0
    missing = missing_for_choice(
        vctx.state, option_cost(refs, vctx.effects), card=card, accounts_first=first
    )
    missing_text = None
    if locked and missing > 0:
        missing_text = _event_text(library, "missing", {"amount": format_kroner(missing)})
    return EventOptionView(
        option=index,
        text=render(option.text, _Kept(nickname=vctx.nickname)),
        amount=amount,
        amount_text=text,
        locked=locked,
        missing_text=missing_text,
        action="ask_family" if own_action(refs, vctx.effects) == "ask_family" else None,
    )


def build_event(vctx: ViewContext) -> EventPart | None:
    """Non-null only while `pending` is `event`."""
    if vctx.pending != "event" or vctx.state is None or vctx.content is None:
        return None
    library = vctx.content
    event = month_event(vctx.state, library)
    if event is None:
        return None
    book = section(vctx.state, LedgerSection)
    # The running costs choices started, and the mobile and ticket charged from 18 (Story
    # 3.3).
    fixed = int(vctx.facts["fixed_costs"]) + int(vctx.facts["own_bills"])  # type: ignore[call-overload]
    per_month = _event_text(library, "per_month", {"amount": format_kroner(-fixed)})
    # The debt is the one definition `goals.debt` gives (the card from Story 7.1, which
    # purchases raise from Story 7.2; the loans join with their stories), what is owed.
    debt = total_debt(vctx.state)
    facts = [
        ("current", book.current.amount, format_kroner(book.current.amount)),
        ("savings", book.savings.amount, format_kroner(book.savings.amount)),
        ("debt", debt, format_kroner(debt)),
        ("fixed", -fixed, per_month),
    ]
    nickname = _Kept(nickname=vctx.nickname)
    return EventPart(
        event_id=event.id,
        title=render(event.title, nickname),
        heading=_event_text(library, "heading"),
        text=render(event.text, nickname),
        scene=SceneView(
            alt=_event_text(library, "scene_alt", {"nickname": vctx.nickname}),
            marker=vctx.nickname,
        ),
        facts=[
            EventFactView(
                key=key, label=_event_text(library, f"fact.{key}"), amount=amount, text=text
            )
            for key, amount, text in facts
        ],
        options=[_option_view(vctx, index, option) for index, option in enumerate(event.options)],
    )


class WellbeingFigure(BaseModel):
    """A wellbeing figure (AD-13): the integer shown, its band and the band's word."""

    value: int
    band: Band
    # «Det går bra», «lavt», «ok»: the word is always shown beside the colour.
    word: str
    # «Vanligvis 50» under the stress and social bars when the month's planned activities
    # move the value from the usual one (Story 6.2); else null.
    usual_text: str | None = None


class WellbeingPartLabels(BaseModel):
    """The three bars' labels: «Stress», «Fritid», «Sosialt»."""

    stress: str
    free_time: str
    social: str


class WellbeingPart(BaseModel):
    """The hub's wellbeing tile (FR-33, UX-DR13): the open month's figures."""

    # «Trivsel», the tile's heading.
    label: str
    # The (i) button's name, «Hva er trivselsmålet?», and the sheet it opens.
    info_label: str
    info_title: str
    info_body: str
    # The score out of 100, with the pill's band and word.
    score: WellbeingFigure
    # The raw stress (its band is on 100 − stress), free time and social life.
    stress: WellbeingFigure
    free_time: WellbeingFigure
    social: WellbeingFigure
    part_labels: WellbeingPartLabels
    # The average over the closed months from 19, banded; null until month 19 is closed.
    average: WellbeingFigure | None
    # «Snittet ditt er 61. Trivselsmålet er 50.», or only the trivselsmål before month 20.
    footer: str


def _wellbeing_text(library: LibraryVersion, key: str, params: dict[str, str] | None = None) -> str:
    return render(library.text(WELLBEING_TEXTS, key).text, params or {})


def build_wellbeing(vctx: ViewContext) -> WellbeingPart | None:
    """Null with no row, no life goal, or an ended life; a completed life reads month 60's
    stored figures, an active one the open month's rule 12 result (not stored)."""
    state, library, config = vctx.state, vctx.content, vctx.config
    if state is None or library is None or config is None or vctx.facts["life_goal"] is None:
        return None
    core = section(state, GameCore)
    usual: tuple[int, int] | None = None
    copy = vctx.after_plan
    lived = stored_month(copy, core.current_month) if copy is not None else None
    if core.status == "completed":
        stored = stored_month(state, LAST_MONTH)
        if stored is None:
            return None
        values = (stored.score, stored.stress, stored.free_time, stored.social)
    elif core.status == "active" and copy is not None and lived is not None:
        # The copy's month, stored by the same step continue runs (Story 6.2).
        own = section(copy, WellbeingSection)
        values = (lived.score, lived.stress, lived.free_time, lived.social)
        if own.stress is not None and own.social is not None:
            usual = (own.stress, own.social)
    elif core.status == "active":
        figures = month_figures(state, config, vctx.facts, core.current_month)
        if figures is None:
            return None
        values = (figures.score, figures.stress, figures.free_time, figures.social)
        usual = (figures.usual_stress, figures.usual_social)
    else:
        return None
    threshold = config.figures.wellbeing_threshold.value
    offset = config.figures.wellbeing_band_offset.value

    def figure(
        value: int, words: str, *, inverted: bool = False, usual_value: int | None = None
    ) -> WellbeingFigure:
        level = band(value, threshold, offset, inverted=inverted)
        return WellbeingFigure(
            value=value,
            band=level,
            word=_wellbeing_text(library, f"{words}.{level}"),
            usual_text=(
                USUAL_TEXT.format(value=usual_value)
                if usual_value is not None and usual_value != value
                else None
            ),
        )

    score, stress, free_time, social = values
    usual_stress, usual_social = usual if usual is not None else (None, None)
    average_value = average_from_19(state)
    average = figure(average_value, "score") if average_value is not None else None
    footer = _wellbeing_text(library, "footer.threshold", {"threshold": str(threshold)})
    if average is not None:
        lead = _wellbeing_text(library, "footer.average", {"average": str(average.value)})
        footer = f"{lead} {footer}"
    return WellbeingPart(
        label=_wellbeing_text(library, "label"),
        info_label=_wellbeing_text(library, "info_label"),
        info_title=_wellbeing_text(library, "info_title"),
        info_body=_wellbeing_text(library, "info_body", {"threshold": str(threshold)}),
        score=figure(score, "score"),
        stress=figure(stress, "stress", inverted=True, usual_value=usual_stress),
        free_time=figure(free_time, "level"),
        social=figure(social, "level", usual_value=usual_social),
        part_labels=WellbeingPartLabels(
            stress=_wellbeing_text(library, "part.stress"),
            free_time=_wellbeing_text(library, "part.free_time"),
            social=_wellbeing_text(library, "part.social"),
        ),
        average=average,
        footer=footer,
    )
