"""The three choices that mattered most on the ending (FR-42, FR-39, Story 4.5). Pure.

`ending_choices` ranks a completed life's choices by their kroner effect and writes each
one's «if you had chosen differently» line and tip, from the stored state, the pinned
library and config alone: no line re-runs months (FR-39).

**The kroner effect** of a choice is the ledger's `choice_money[choice:<seq>]`: `in − out
+ earned − charged` of the calls it caused (AD-9), so own-account transfers, loans and
debt payments count as 0 and their interest counts. The ranked entries are the records of
kind `event` and `option` with a total other than 0, and each group of two or more
`activity` records of one `activity_kind` (Story 6.2 records them; one alone is never an
entry) with its summed total. They are sorted by the absolute effect, largest first, ties
to the earliest by (month, sequence number) of the record (a group: its first record),
and the first three are shown; fewer when fewer have an effect.

**The hollow win** (FR-42): what lowered wellbeing most takes third place when it isn't
shown already (replacing the third, or after the others when there are fewer): the choice
or group with the most negative wellbeing effect (ties to the earliest), or the rule 12
row among `ENDING_RULE_ROWS` with the most negative weighted total
(`wellbeing.rule_totals`, ties in row order) when that row lowered wellbeing more; a tie
between the two goes to the choice. A wellbeing effect is the stored stress and social
total (`wellbeing.choice_totals`) on rule 12's scale with the goal's weights, exact
(`wellbeing.weighted`). With neither, nothing is added. (D1 in the Epic 4 retro,
2026-12-11: a row was only used when no choice lowered wellbeing, so a choice at −2 took
the place from a row at −14.)

**The line** (FR-39), the first that applies: (1) the debt cost, when the choice's share of
the interest charged (`ledger.choice_interest`) is above 0; (2) the money kept, when the
direct kroner effect of another option in the same event differs: the compared option is
the one whose direct effect differs most from the chosen one's (ties to the one listed
first), and the difference is grown with savings interest month by month from the month
after the choice to month 60 (rule 2), «… kr mer …» or «… kr mindre …» by its sign, with a
positive amount; an open option is compared with not taking it («… mer» when not taking it
would have kept more, «… mindre» when it paid; the moped, Story 8.3, has its own lines: a
buy's with no figure, a sale's with what it brought in); (3) otherwise a line that no money would
differ, with the wellbeing difference to the compared option when it isn't 0. A group's
line is its cost (what it paid, without its interest) grown from each record's month,
plus the interest it was charged («… mer», «… mindre» when it paid, or no money
difference at 0), then whether its summed wellbeing effect raised or lowered wellbeing
(none when it shows as 0; D3 in the Epic 4 retro: a sum over five years isn't on the
0-100 scale the player knows). Goal 3's experience adds after its line that not taking it
would have missed the goal, when the goal was reached (D1). A rule's line is its own text. The
entry a hollow win adds in third place with a kroner effect also gets `line.hollow`, the
wellbeing it lowered, so the player sees why it is there (#388).

A direct kroner effect is the money at the pick plus the monthly costs the option starts,
over the months they ran (#388, FR-39 «the rules for … instalments»; from the fact
`everyday_costs`, never re-run): a gift option's `−spent` of the stored gift (the draw
store's `1:pengegave:start`; only the options eligible for that gift are compared), an
event option's sum of its effects' `money()` at the pick and `−monthly_cost()` in each
month of the run, and an open option's `−price` (its FR-18 row) plus its effects'
`money()`. The run is the months the chosen option's cost was charged (from the month
after the choice up to its stop or month 60); when the chosen option started no cost,
the months after the choice to month 60, as another option's cost would have run. The
difference is one running amount grown with savings interest, as on a savings account:
the pick's difference from the month after the choice, and each month's cost difference
added in its month and grown from the month after. So a gift's amount (the ledger's, with
the interest its saved part earned while the player kept it) differs from its line on
purpose: the line grows the direct difference, as if all else were equal and the money
stood on a savings account, never what the player did later (FR-39, D15, #391).

**The tip** (FR-42): an event option's own `ending_text`, else `tip.<mechanism>_<sign>` of
the event's first mechanism (`cost` for a negative effect, `gain` for a positive one); an
open option's own tip, else `tip.cost` or `tip.gain`; a choice with no kroner effect
`tip.wellbeing`; a group `tip.activities`; a rule none. Every text is the library's
`ending` texts; `year` imports only `app.shared`.

The card warning's answer (Story 7.6) is an `event` record with no library event (id
`card_warning`), no money and no wellbeing: it is never ranked, nor the hollow win.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal, cast

from pydantic import BaseModel

from app.features.year.engine.ending import goal_result_of
from app.shared.engine.choices import ChoiceRecord, ChoicesSection
from app.shared.engine.content_model import (
    ENDING_RULE_ROWS,
    EXPERIENCE_OPTION,
    MOPED_GIFT_OPTION,
    MOPED_OPTION,
    MOPED_SELL_OPTION,
    ConfigVersion,
    EffectRef,
    Event,
    GiftEvent,
    LibraryVersion,
    LifeGoal,
    UnlockOption,
    WellbeingWeights,
)
from app.shared.engine.context import EffectTable
from app.shared.engine.costs import EverydayCost, charged_in
from app.shared.engine.draws import DrawStore, pengegave_key, store_key
from app.shared.engine.effects import handler_for, typed_params
from app.shared.engine.format import format_kroner, format_points, format_signed_kroner, render
from app.shared.engine.goals import EXPERIENCE
from app.shared.engine.ledger import LedgerSection, choice_cause
from app.shared.engine.rounding import round_half_up
from app.shared.engine.selection import CARD_WARNING
from app.shared.engine.state import LAST_MONTH, section
from app.shared.engine.unlocks import row_for
from app.shared.engine.view import MONTHS_PER_YEAR, TEASER_TEXTS
from app.shared.engine.wellbeing import PartTotals, WellbeingSection, weighted, weights_for

ENDING_TEXTS = "ending"
# The moped's texts (Story 8.3): a sale's name.
BELONGINGS_TEXTS = "belongings"
EXPLAIN_TEXTS = "explain"
# FR-42: up to three choices.
SHOWN = 3
# The month the gift is drawn in (FR-11): its amount is stored under this month's key.
GIFT_MONTH = 1
# A group of activities is two or more of one kind (FR-42); one alone is never an entry.
GROUP_MIN = 2

EntryKind = Literal["choice", "group", "rule"]


class EndingChoice(BaseModel):
    """One of the choices that mattered most (surface 25, Story 4.5)."""

    # `choice:<seq>`, `group:<activity kind>` or `rule:<row>`.
    id: str
    # The event's title, «Pengegaven», the open option's name, the group's name, or the
    # rule's name.
    title: str
    # The kroner effect (raw signed kroner, for comparisons only); 0 for an entry that
    # only changed wellbeing.
    amount: int
    # «−15 000 kr», or «Trivsel −4» when the entry has no kroner effect.
    amount_text: str
    # The «if you had chosen differently» line (FR-39).
    line: str
    # The pre-written tip (FR-42), shown as a meta line; null for a rule.
    tip: str | None


@dataclass(frozen=True, slots=True)
class _Entry:
    kind: EntryKind
    # A choice's record, a group's records in order; empty for a rule.
    records: tuple[ChoiceRecord, ...]
    # The kroner effect (AD-9's choice money; a group's sum; 0 for a rule).
    effect: int
    # The weighted wellbeing effect, exact.
    wellbeing: Decimal
    # The group's activity kind, or the rule's row.
    name: str = ""

    @property
    def id(self) -> str:
        if self.kind == "choice":
            return choice_cause(self.records[0].seq)
        return f"{self.kind}:{self.name}"

    @property
    def order(self) -> tuple[int, int]:
        """(month, seq) of the record, or of a group's first record."""
        first = self.records[0]
        return first.month, first.seq


class _Kept(dict[str, str]):
    """Fills the placeholders it has and leaves any other as written (an option's text is
    rendered as the event gate renders it)."""

    def __missing__(self, key: str) -> str:
        return "{" + key + "}"


def _sold(record: ChoiceRecord) -> bool:
    """Whether the record is a moped sale: kind `option` on `moped`, option 1 (Story 8.3)."""
    return (
        record.kind == "option"
        and record.event_id == MOPED_OPTION
        and record.option == MOPED_SELL_OPTION
    )


def _text(library: LibraryVersion, key: str, params: Mapping[str, str] | None = None) -> str:
    return render(library.text(ENDING_TEXTS, key).text, params or {})


def grown(amount: int, month: int, rate: Decimal) -> int:
    """`amount` grown with savings interest (rule 2) month by month, from the month after
    `month` to month 60: each month adds `round_half_up(a × rate / 12)`. A negative amount
    grows to the same size with its sign."""
    for _ in range(month + 1, LAST_MONTH + 1):
        amount += round_half_up(Decimal(amount) * rate / MONTHS_PER_YEAR)
    return amount


# --- ranking -------------------------------------------------------------------------------


def _totals(state: BaseModel, cause: str) -> PartTotals:
    return section(state, WellbeingSection).choice_totals.get(cause, PartTotals())


def _wellbeing(
    state: BaseModel, records: Sequence[ChoiceRecord], weights: WellbeingWeights | None
) -> Decimal:
    if weights is None:
        return Decimal(0)
    return sum(
        (weighted(_totals(state, choice_cause(r.seq)), weights) for r in records), Decimal(0)
    )


def _entries(
    state: BaseModel, weights: WellbeingWeights | None
) -> tuple[list[_Entry], list[_Entry]]:
    """(the choices and groups that can be ranked or be the hollow win, the same with a
    kroner effect)."""
    money = section(state, LedgerSection).choice_money
    records = section(state, ChoicesSection).records
    entries: list[_Entry] = []
    for record in records:
        if record.kind == "activity" or record.event_id == CARD_WARNING:
            continue
        effect = money.get(choice_cause(record.seq), 0)
        entries.append(_Entry("choice", (record,), effect, _wellbeing(state, [record], weights)))
    groups: dict[str, list[ChoiceRecord]] = {}
    for record in records:
        if record.kind == "activity" and record.activity_kind is not None:
            groups.setdefault(record.activity_kind, []).append(record)
    for kind, members in groups.items():
        if len(members) < GROUP_MIN:
            continue
        effect = sum(money.get(choice_cause(r.seq), 0) for r in members)
        entries.append(
            _Entry("group", tuple(members), effect, _wellbeing(state, members, weights), kind)
        )
    entries.sort(key=lambda entry: entry.order)
    return entries, [entry for entry in entries if entry.effect != 0]


def _rule_entry(state: BaseModel, weights: WellbeingWeights | None) -> _Entry | None:
    """The rule 12 row with a text that lowered wellbeing most, ties in row order."""
    if weights is None:
        return None
    totals = section(state, WellbeingSection).rule_totals
    lowest: _Entry | None = None
    for row in ENDING_RULE_ROWS:
        effect = weighted(totals.get(row, PartTotals()), weights)
        # Below 0 as shown («Trivsel −1» or lower), never a «Trivsel 0» in the hollow place.
        if round_half_up(effect) < 0 and (lowest is None or effect < lowest.wellbeing):
            lowest = _Entry("rule", (), 0, effect, row)
    return lowest


def ranked(
    state: BaseModel, weights: WellbeingWeights | None, *, hollow: bool
) -> tuple[list[_Entry], str | None]:
    """The entries shown, in order: the three largest kroner effects, and in a hollow win
    the choice, group or rule that lowered wellbeing most in third place; and the id of
    the entry the hollow win added, None when it added none."""
    entries, with_effect = _entries(state, weights)
    shown = sorted(with_effect, key=lambda e: (-abs(e.effect), e.order))[:SHOWN]
    if not hollow:
        return shown, None
    # Lowered as shown: a weighted −0.3 rounds to «Trivsel 0» and lowered nothing a player
    # can see.
    lowered = [entry for entry in entries if round_half_up(entry.wellbeing) < 0]
    worst = min(lowered, key=lambda e: (e.wellbeing, e.order)) if lowered else None
    rule = _rule_entry(state, weights)
    # The row only when it lowered wellbeing more: a tie goes to the choice (D1).
    if rule is not None and (worst is None or rule.wellbeing < worst.wellbeing):
        worst = rule
    if worst is None or any(entry.id == worst.id for entry in shown):
        return shown, None
    added = [*shown[: SHOWN - 1], worst] if len(shown) == SHOWN else [*shown, worst]
    return added, worst.id


# --- the direct kroner effects ---------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class _Direct:
    """An option's direct kroner effect: the money at the pick, and the cost a month it
    starts (positive), charged in each month of the run."""

    pick: int
    monthly: int = 0

    def total(self, months: int) -> int:
        return self.pick - self.monthly * months


def _direct(refs: Sequence[EffectRef], effects: EffectTable) -> _Direct:
    """An option's money at the pick and the monthly cost its effects start."""
    pick = monthly = 0
    for ref in refs:
        params = ref.typed
        if params is None:
            params = typed_params(handler_for(effects, ref), ref)
        pick += params.money()
        monthly += params.monthly_cost()
    return _Direct(pick, monthly)


def _money(refs: Sequence[EffectRef], effects: EffectTable) -> int:
    """The money of an option's effects at the pick (a monthly cost is 0 then)."""
    return _direct(refs, effects).pick


def _everyday_costs(facts: Mapping[str, object]) -> tuple[EverydayCost, ...]:
    """The fact `everyday_costs` (every cost an option started), () with none."""
    costs = facts.get("everyday_costs")
    if not isinstance(costs, (tuple, list)):
        return ()
    return tuple(cost for cost in costs if isinstance(cost, EverydayCost))


def _run(record: ChoiceRecord, facts: Mapping[str, object]) -> list[int]:
    """The months a monthly cost of the choice ran or would have run: the months the
    chosen option's cost was charged in, or with no cost of its own, every month after
    the choice to month 60."""
    cause = choice_cause(record.seq)
    cost = next((c for c in _everyday_costs(facts) if c.id == cause), None)
    if cost is None:
        return list(range(record.month + 1, LAST_MONTH + 1))
    return [m for m in range(cost.from_month, LAST_MONTH + 1) if charged_in(cost, m)]


def _gift_amount(state: BaseModel) -> int | None:
    return section(state, DrawStore).values.get(store_key(GIFT_MONTH, pengegave_key()))


def _directs(
    state: BaseModel, event: Event | GiftEvent, effects: EffectTable
) -> dict[int, _Direct]:
    """Each comparable option's direct kroner effect by its index, in content order."""
    if isinstance(event, GiftEvent):
        amount = _gift_amount(state)
        if amount is None:
            return {}
        return {
            index: _Direct(-option.split(amount)[1])
            for index, option in enumerate(event.options)
            if option.eligible_for(amount)
        }
    return {index: _direct(option.effects, effects) for index, option in enumerate(event.options)}


# --- the texts -----------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class _Texts:
    state: BaseModel
    library: LibraryVersion
    config: ConfigVersion
    goal: LifeGoal | None
    weights: WellbeingWeights | None
    effects: EffectTable
    nickname: str
    facts: Mapping[str, object]

    @property
    def reached(self) -> bool:
        """Whether rule 13's check after month 60 found the goal reached."""
        result = goal_result_of(self.state, self.facts, self.config)
        return result is not None and result.reached

    @property
    def rate(self) -> Decimal:
        return self.config.figures.savings_interest_rate.value

    def points(self, value: Decimal) -> str:
        return format_points(round_half_up(value))

    def option_text(self, event: Event | GiftEvent, index: int) -> str:
        params = _Kept(nickname=self.nickname)
        amount = _gift_amount(self.state)
        if isinstance(event, GiftEvent) and amount is not None:
            params["amount"] = format_kroner(amount)
        return render(event.options[index].text, params)

    def item_name(self, option: str) -> str:
        item = self.library.options.get(option)
        if item is not None:
            return item.name
        return render(self.library.text(TEASER_TEXTS, f"name.{option}").text, {})

    def group_name(self, kind: str) -> str:
        listed = next((k for k in self.library.lists.activity_kinds if k.id == kind), None)
        return listed.name if listed is not None else kind

    # --- the title ---

    def title(self, entry: _Entry) -> str:
        if entry.kind == "rule":
            return _text(self.library, f"rule_name.{entry.name}")
        if entry.kind == "group":
            return self.group_name(entry.name)
        record = entry.records[0]
        if _sold(record):
            return render(self.library.text(BELONGINGS_TEXTS, "moped.sale").text, {})
        if record.kind == "option":
            return self.item_name(record.event_id)
        event = self.library.event(record.event_id)
        if isinstance(event, GiftEvent):
            return render(self.library.text(EXPLAIN_TEXTS, "share.pengegave").text, {})
        return render(event.title, _Kept(nickname=self.nickname))

    # --- the line ---

    def line(self, entry: _Entry) -> str:
        if entry.kind == "rule":
            return _text(self.library, f"rule.{entry.name}")
        if entry.kind == "group":
            return self.group_line(entry)
        record = entry.records[0]
        cause = choice_cause(record.seq)
        interest = section(self.state, LedgerSection).choice_interest.get(cause, 0)
        if interest > 0:
            return _text(self.library, "line.debt", {"amount": format_kroner(interest)})
        if record.kind == "option":
            return self.option_line(record)
        return self.event_line(record, entry)

    def kept(self, key: str, option: str, diff: int, month: int) -> str:
        amount = format_kroner(abs(grown(diff, month, self.rate)))
        return _text(self.library, key, {"option": option, "amount": amount})

    def run_diff(self, record: ChoiceRecord, chosen: _Direct, other: _Direct) -> int:
        """What the other option would have kept by month 60: the pick's difference grown
        from the choice's month, and each month's cost difference grown from its month."""
        months = set(_run(record, self.facts))
        saved = chosen.monthly - other.monthly
        # One running amount, as on a savings account: each month's interest on what was
        # kept before it, then that month's cost difference (rule 2, rounded each month).
        amount = other.pick - chosen.pick
        for month in range(record.month + 1, LAST_MONTH + 1):
            amount += round_half_up(Decimal(amount) * self.rate / MONTHS_PER_YEAR)
            if month in months:
                amount += saved
        return amount

    def event_line(self, record: ChoiceRecord, entry: _Entry) -> str:
        event = self.library.event(record.event_id)
        directs = _directs(self.state, event, self.effects)
        chosen = directs.get(record.option)
        others = [(i, d) for i, d in directs.items() if i != record.option]
        none = _text(self.library, "line.none")
        if chosen is None or not others:
            return none
        # The option whose direct effect over the run differs most; ties to the one
        # listed first.
        months = len(_run(record, self.facts))
        mine = chosen.total(months)
        index, direct = max(others, key=lambda item: (abs(item[1].total(months) - mine), -item[0]))
        option = self.option_text(event, index)
        if direct.total(months) != mine:
            diff = self.run_diff(record, chosen, direct)
            key = "line.more" if diff > 0 else "line.less"
            amount = format_kroner(abs(diff))
            return _text(self.library, key, {"option": option, "amount": amount})
        if self.weights is None:
            return none
        compared = event.options[index]
        other = weighted(PartTotals(stress=compared.stress, social=compared.social), self.weights)
        points = round_half_up(entry.wellbeing - other)
        if not points:
            return none
        params = {"option": option, "points": format_points(points)}
        return f"{none} {_text(self.library, 'line.wellbeing', params)}"

    def open_direct(self, record: ChoiceRecord) -> int:
        """An open option's direct kroner effect: −price (its FR-18 row) + its effects."""
        row = row_for(self.config, cast(UnlockOption, record.event_id), self.goal)
        price = self.config.figures.unlock_price(row) if row is not None else None
        item = self.library.options.get(record.event_id)
        effects = _money(item.effects, self.effects) if item is not None else 0
        return -(price or 0) + effects

    def option_line(self, record: ChoiceRecord) -> str:
        if record.event_id == MOPED_OPTION:
            return self.moped_line(record)
        diff = -self.open_direct(record)
        if not diff:
            return _text(self.library, "line.none")
        key = "line.skipped" if diff > 0 else "line.skipped_less"
        line = self.kept(key, self.item_name(record.event_id), diff, record.month)
        if record.event_id == EXPERIENCE_OPTION and self.goal == EXPERIENCE and self.reached:
            # Not taking it would have missed the goal (D1 in the Epic 4 retro); said only
            # when the goal was reached, never on a goal 3 life that ended below 0.
            return f"{line} {_text(self.library, 'line.experience_goal')}"
        return line

    def moped_line(self, record: ChoiceRecord) -> str:
        """The moped's lines (Story 8.3, PR #400 review). A sale says what it brought in (its
        choice money, not grown). A buy has no figure: what not buying would have kept is the
        price and each month's insurance and fuel grown from the month it was paid, less the
        ticket each month the moped saved; the ledger keeps only the sum under the buying
        choice's cause, so a figure grown from the buying month would overstate it."""
        if record.option == MOPED_SELL_OPTION:
            money = section(self.state, LedgerSection).choice_money
            amount = format_kroner(money.get(choice_cause(record.seq), 0))
            return _text(self.library, "line.sold", {"amount": amount})
        if record.option == MOPED_GIFT_OPTION:
            # Story 8.4: a gift moped cost nothing to get, so its line names no purchase.
            return _text(self.library, "line.moped_gift")
        return _text(self.library, "line.moped")

    def group_line(self, entry: _Entry) -> str:
        book = section(self.state, LedgerSection)
        total = 0
        for record in entry.records:
            cause = choice_cause(record.seq)
            interest = book.choice_interest.get(cause, 0)
            cost = -book.choice_money.get(cause, 0) - interest
            total += grown(cost, record.month, self.rate) + interest
        name = self.group_name(entry.name)
        line = _text(self.library, "line.none")
        if total:
            params = {"option": name[:1].lower() + name[1:], "amount": format_kroner(abs(total))}
            line = _text(self.library, "line.group" if total > 0 else "line.group_less", params)
        # The direction as shown, none at «0» (D3 in the Epic 4 retro).
        points = round_half_up(entry.wellbeing)
        if not points:
            return line
        key = "line.group_wellbeing_up" if points > 0 else "line.group_wellbeing_down"
        return f"{line} {_text(self.library, key)}"

    def hollow_line(self, entry: _Entry) -> str:
        """The line of the entry the hollow win added: with a kroner effect, its own line
        and then the wellbeing it lowered, so the player sees why it is there (#388). A
        group's line already ends with its wellbeing; an entry with no kroner effect shows
        it as its amount."""
        line = self.line(entry)
        if entry.kind != "choice" or not entry.effect:
            return line
        hollow = _text(self.library, "line.hollow", {"points": self.points(entry.wellbeing)})
        return f"{line} {hollow}"

    # --- the tip ---

    def tip(self, entry: _Entry) -> str | None:
        if entry.kind == "rule":
            return None
        if entry.kind == "group":
            return _text(self.library, "tip.activities")
        record = entry.records[0]
        if _sold(record):
            return _text(self.library, "tip.moped_sold")
        if record.kind == "option":
            item = self.library.options.get(record.event_id)
            if item is not None and item.tip is not None:
                return item.tip
            return self.signed_tip(entry, "tip.cost", "tip.gain")
        event = self.library.event(record.event_id)
        option = event.options[record.option] if record.option < len(event.options) else None
        own = getattr(option, "ending_text", None)
        if own is not None:
            return cast(str, own)
        mechanism = event.mechanisms[0]
        return self.signed_tip(entry, f"tip.{mechanism}_cost", f"tip.{mechanism}_gain")

    def signed_tip(self, entry: _Entry, cost: str, gain: str) -> str:
        if entry.effect == 0:
            return _text(self.library, "tip.wellbeing")
        return _text(self.library, cost if entry.effect < 0 else gain)

    # --- the amount ---

    def amount_text(self, entry: _Entry) -> str:
        if entry.effect:
            return format_signed_kroner(entry.effect)
        return _text(self.library, "amount.wellbeing", {"points": self.points(entry.wellbeing)})


def ending_choices(
    state: BaseModel,
    library: LibraryVersion,
    config: ConfigVersion,
    facts: Mapping[str, object],
    effects: EffectTable,
    nickname: str,
    *,
    hollow: bool,
) -> list[EndingChoice]:
    """The choices that mattered most, with their lines and tips; empty with none."""
    goal = cast(LifeGoal | None, facts.get("life_goal"))
    weights = weights_for(config, goal) if goal is not None else None
    texts = _Texts(state, library, config, goal, weights, effects, nickname, facts)
    entries, added = ranked(state, weights, hollow=hollow)
    return [
        EndingChoice(
            id=entry.id,
            title=texts.title(entry),
            amount=entry.effect,
            amount_text=texts.amount_text(entry),
            line=texts.hollow_line(entry) if entry.id == added else texts.line(entry),
            tip=texts.tip(entry),
        )
        for entry in entries
    ]
