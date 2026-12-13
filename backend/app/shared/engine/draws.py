"""Deterministic draws and the draw store (AD-6). Pure.

`draw_index(seed, month, key, n)` is the one draw function: SHA-256 over the canonical
JSON `[seed, month, key]`, read as a big-endian integer, modulo `n`. It never depends on
request order, `hash()` or `random`. Draw keys are built only here, one function per
draw kind (`<kind>:<content id or slot>`).

Every drawn result is stored in the kernel section `draws` under `"<month>:<key>"` the
first time and read back after that, so a resumed playthrough sees the same result and
other units read it instead of drawing again. Tests force a result by pre-filling the
store, never by patching the draw function. `ctx.draws` is a `Draws` bound to the
playthrough's seed; a handler draws only under its own keys.
"""

import hashlib
import json
from collections.abc import Callable
from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict

from app.shared.engine.state import section, with_section


class DrawStore(BaseModel):
    """The kernel section `draws`: each drawn result by `"<month>:<key>"`."""

    model_config = ConfigDict(frozen=True)

    values: dict[str, int] = {}


def draw_index(seed: int, month: int, key: str, n: int) -> int:
    """A number in `0 … n − 1` from (seed, month, key) alone."""
    if n < 1:
        raise ValueError("a draw needs at least one outcome")
    encoded = json.dumps([seed, month, key], separators=(",", ":"), ensure_ascii=False)
    digest = hashlib.sha256(encoded.encode("utf-8")).digest()
    return int.from_bytes(digest, "big") % n


def store_key(month: int, key: str) -> str:
    """Where a draw is kept in the draw store."""
    return f"{month}:{key}"


# --- draw keys: one function per draw kind -------------------------------------------


def pengegave_key() -> str:
    """The pengegave, drawn once at the start for month 1 (FR-11)."""
    return "pengegave:start"


def selection_key(kind: str) -> str:
    """The selection step's draw of one `kind` (`event`) among the month's eligible
    candidates, sorted by content id (AD-6, AD-8); the draw stores the index."""
    return f"selection:{kind}"


def invitation_count_key() -> str:
    """The selection step's draw of how many invitations the month may get, 0 up to
    config's `invitations_per_month` (FR-55 «0-2 a month are drawn»; review of #389).
    Drawn only in a month with an eligible drawn invitation."""
    return "selection:invitations"


def message_slot_key(slot: int) -> str:
    """The selection step's draw of the message in the month's `slot` (0 first, in fill
    order) among the eligible drawn messages of its category not drawn yet, sorted by
    content id (Story 5.2): one key per slot, so the draws are without replacement."""
    return f"selection:message:{slot}"


def follow_up_delay_key(follow_up_id: str) -> str:
    """The selection step's draw of a boomerang follow-up's delay from its opener's range,
    stored at the month the opener was chosen in; the draw stores the delay in months,
    the range's min plus the index (Story 5.5, FR-46c)."""
    return f"follow_up:delay:{follow_up_id}"


def unexpected_month_key(slot: int) -> str:
    """The `money` slice's draw of the month of the year's unexpected expense in `slot` (0
    first), stored at the year's first month, among the year's months no earlier slot took
    (never game month 1); the draw stores the month itself (Story 3.5, FR-24)."""
    return f"unexpected:month:{slot}"


def unexpected_kind_key(slot: int) -> str:
    """The `money` slice's draw of the expense in `slot` among the expenses eligible in its
    drawn month, sorted by content id, stored at the year's first month; the draw stores
    the index (Story 3.5)."""
    return f"unexpected:kind:{slot}"


def unexpected_general_key(slot: int) -> str:
    """The `money` slice's draw of the expense that replaces `slot`'s when it no longer
    fits in its month (a moped sold since the draw), among the eligible expenses that
    require no flag, sorted by content id, stored at that month (Story 3.5)."""
    return f"unexpected:general:{slot}"


def extra_shift_chance_key() -> str:
    """The `work` slice's draw of whether the employer offers extra shifts in a game year
    (Story 6.6, FR-55 «a chance per in-game year»), stored at the year's first month; the
    draw stores 1 (offered) or 0."""
    return "extra_shifts:chance"


def extra_shift_month_key() -> str:
    """The `work` slice's draw of the month the employer's extra-shift offer comes in
    (Story 6.6, #416): made in each month where the offer can come while the year's offer
    is due and hasn't come, among the months left of the year (to month 59 at most), and
    stored at that month; the draw stores the month it picks, and the offer comes when it
    picks its own month."""
    return "extra_shifts:pick"


def one_off_shift_key(slot: int) -> str:
    """The `work` slice's draw of the one-off shift in the month's `slot` (0 first) among
    the shifts offered at the player's age not drawn yet, sorted by id (Story 6.7, FR-47):
    one key per slot, so the draws are without replacement; the draw stores the index."""
    return f"one_off_shift:{slot}"


def moped_insurance_share_key() -> str:
    """The `belongings` slice's draw of whether the parents pay part of the moped insurance
    (rule 14), among 10 000 outcomes, stored at the month the player gets the first moped;
    a later moped reads the slice's stored result and draws nothing (Story 8.3)."""
    return "moped:parents_insurance"


def moped_same_month_loss_key() -> str:
    """The `belongings` slice's draw of what a bought moped loses if it is sold in the month
    it was bought (#423): among 10 001 outcomes, a share from config's minimum to maximum,
    stored at the buying month when the moped is bought, so the sale (and every view before
    it) reads the same amount."""
    return "moped:same_month_loss"


def car_licence_gift_key() -> str:
    """The `belongings` slice's draw of whether the family gives the car licence (Story 8.5,
    FR-30), among 10 000 outcomes, stored at the first month the car licence's FR-18 row is
    open (month 37 at 18, or the next month a document from before the story opens); the
    slice stores the result in its section and draws nothing after that."""
    return "car_licence:gift"


def drawn_offer_key(message_id: str) -> str:
    """The selection step's draw of a drawn offer's year (Story 8.4, FR-55): stored at the
    game year's first month, drawn in the year's first month the offer is eligible among that
    month and the year's later ones × 10 000 outcomes (review of #405); the stored index is
    absolute, `slot, outcome = divmod(index, 10 000)`, and the offer comes in the year's month
    `slot` (0-11) when `outcome` is below its chance × 10 000."""
    return f"drawn_offer:{message_id}"


def family_help_key(source: str) -> str:
    """The `credit` slice's draw of family's answer when the player asks for help in
    `source` (an event's content id, or `card_warning`), stored at the month it is asked in,
    among 100 outcomes that config's `family_help_odds` share out (Story 7.4, FR-27): one
    answer per event or crisis month, so asking again reads it back."""
    return f"family_help:{source}"


# --- the bound draw functions -------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Draws:
    """The draw functions bound to one playthrough's seed (`ctx.draws`)."""

    seed: int

    def draw[S: BaseModel](
        self,
        state: S,
        month: int,
        key: str,
        n: int,
        *,
        value: Callable[[int], int] | None = None,
    ) -> tuple[S, int]:
        """The stored result for (month, key), or a new draw stored in the state.

        `value` turns the drawn index into the result that is stored and returned (the
        pengegave stores its amount, not the index), so a pre-filled store holds what the
        owner reads back. A miss returns a new state with the result written back.
        """
        store = section(state, DrawStore)
        where = store_key(month, key)
        if where in store.values:
            return state, store.values[where]
        index = draw_index(self.seed, month, key, n)
        result = value(index) if value is not None else index
        return with_section(state, DrawStore(values={**store.values, where: result})), result
