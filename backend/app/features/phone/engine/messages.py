"""The `phone` slice's message proposers (FR-55, AD-8, Story 5.2). Pure.

Proposers never draw and never decide: the kernel's selection step checks eligibility,
applies the cap and the fill order, draws, and stores what arrives in its `messages`
section. The phone reads only facts and kernel sections.

- `propose_drawn_messages`: every message of the pinned library with a drawn arrival, in
  id order, as a drawn candidate of its kind's category: `info`, or `invitation` (Story
  6.2). The step keeps the ones whose age, flags and one-off rule fit. Story 8.4: also
  every drawn offer (arrival `drawn_offer`), as a drawn candidate of category `offer`; the
  step decides with its year draw whether it comes this month.
- `propose_bank_messages`: the triggered bank messages.
  - Goal 1's thresholds (only for `life_goal == save_big`): a threshold `t` is passed
    when `net_savings × 100 ≥ t × goal_target_save_big`, on exact amounts. Every
    threshold up to the highest one passed counts as passed, so only the highest passed
    one is proposed, and only when it is above the highest one already sent or waiting
    (`messages.arrived` and `carried`). Its group is `goal_1` and its rank the
    threshold, so a waiting lower one is dropped. `{amount}` is goal 1's target.
  - The savings-interest message, once: the first month the interest earned so far is
    above config's `interest_message_threshold` («over 50 kr», so exactly 50 doesn't
    send it). `{amount}` is the interest earned so far.
- `propose_offer_messages` (Story 5.3): the offer messages due this month, from the FR-18
  table (`offers_due`, for the player's `life_goal` fact), in table order, then id order
  within a row. Each is an `offer` candidate: the step lets it through outside the cap
  unless a blocking flag is set. A row with no offer message proposes nothing; the content
  check's offer gate reports it. Story 5.4: an option that is taken (spent, or held by its
  one-at-a-time rule, `option_state`) proposes nothing either.
"""

from collections.abc import Iterable
from typing import cast

from pydantic import BaseModel

from app.features.phone.engine.options import option_state
from app.shared.engine.content_model import (
    GOAL_THRESHOLDS,
    DrawnArrival,
    DrawnOfferArrival,
    GoalThresholdArrival,
    LibraryVersion,
    LifeGoal,
    Message,
    OfferArrival,
    SavingsInterestArrival,
)
from app.shared.engine.context import KernelContext
from app.shared.engine.format import format_kroner
from app.shared.engine.goals import net_savings
from app.shared.engine.ledger import interest_earned_so_far
from app.shared.engine.selection import MessageCandidate, MessagesSection
from app.shared.engine.state import section
from app.shared.engine.unlocks import offers_due

GOAL_1 = "save_big"
GOAL_1_GROUP = "goal_1"


def _candidate(message: Message, **extra: object) -> MessageCandidate:
    return MessageCandidate.model_validate({"id": message.id, "version": message.version, **extra})


def propose_drawn_messages(
    state: BaseModel, ctx: KernelContext, month: int
) -> list[MessageCandidate]:
    """Every drawn message, in id order, as a drawn candidate of its kind's category
    (`info`, or `invitation`, Story 6.2), and every drawn offer as a drawn `offer` candidate
    (Story 8.4)."""
    return [
        _candidate(message, category=message.kind, drawn=True)
        for message in ctx.content.messages.values()
        if isinstance(message.arrival, DrawnArrival | DrawnOfferArrival)
    ]


def passed_threshold(net: int, target: int) -> int | None:
    """The highest goal 1 threshold `net` has passed, on exact amounts; None for none."""
    passed = [t for t in GOAL_THRESHOLDS if net * 100 >= t * target]
    return max(passed) if passed else None


def _held(state: BaseModel, library: LibraryVersion) -> Iterable[Message]:
    """The messages that arrived or wait in `carried`, as the library has them."""
    stored = section(state, MessagesSection)
    for item in [*stored.arrived, *stored.carried]:
        message = library.messages.get(item.id)
        if message is not None:
            yield message


def _threshold_message(library: LibraryVersion, threshold: int) -> Message | None:
    for message in library.messages.values():
        arrival = message.arrival
        if isinstance(arrival, GoalThresholdArrival) and arrival.threshold == threshold:
            return message
    return None


def _interest_message(library: LibraryVersion) -> Message | None:
    for message in library.messages.values():
        if isinstance(message.arrival, SavingsInterestArrival):
            return message
    return None


def propose_bank_messages(
    state: BaseModel, ctx: KernelContext, month: int
) -> list[MessageCandidate]:
    """Goal 1's highest newly passed threshold, then the savings-interest message."""
    library, figures = ctx.content, ctx.config.figures
    held = list(_held(state, library))
    candidates: list[MessageCandidate] = []
    if ctx.facts.get("life_goal") == GOAL_1:
        target = figures.goal_target_save_big.value
        passed = passed_threshold(net_savings(state), target)
        sent = [m.arrival.threshold for m in held if isinstance(m.arrival, GoalThresholdArrival)]
        message = _threshold_message(library, passed) if passed is not None else None
        if message is not None and passed is not None and passed > max(sent, default=0):
            candidates.append(
                _candidate(
                    message,
                    category="bank",
                    drawn=False,
                    params={"amount": format_kroner(target)},
                    group=GOAL_1_GROUP,
                    rank=passed,
                )
            )
    interest = _interest_message(library)
    already = any(isinstance(m.arrival, SavingsInterestArrival) for m in held)
    earned = interest_earned_so_far(state)
    if interest is not None and not already and earned > figures.interest_message_threshold.value:
        candidates.append(
            _candidate(
                interest, category="bank", drawn=False, params={"amount": format_kroner(earned)}
            )
        )
    return candidates


def propose_offer_messages(
    state: BaseModel, ctx: KernelContext, month: int
) -> list[MessageCandidate]:
    """The offer messages due in `month` for the player's life goal, as offer candidates."""
    goal = cast("LifeGoal | None", ctx.facts.get("life_goal"))
    candidates: list[MessageCandidate] = []
    for row in offers_due(ctx.config, month, goal):
        item = ctx.content.options.get(row.option)
        shown = option_state(state, ctx.config, ctx.facts, item, month) if item else None
        if shown is not None and shown.status == "taken":
            continue
        candidates += [
            _candidate(message, category="offer", drawn=False)
            for message in sorted(ctx.content.messages.values(), key=lambda m: m.id)
            if isinstance(message.arrival, OfferArrival) and message.arrival.option == row.option
        ]
    return candidates
