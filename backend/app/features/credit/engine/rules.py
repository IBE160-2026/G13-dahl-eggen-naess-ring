"""Rule 5's figures (FR-26, Story 7.1): the month's interest, the minimum, the fixed
amount's range and the minimum-only payoff. Pure.

The one place the card's arithmetic lives: the debt step (`bill.py`), the actions and the
view all call it, so the panel never disagrees with the bill. Every rate is config's
`Decimal`, and every rounding goes through rule 2's `round_half_up`.

- `monthly_interest(balance)`: balance × `card_interest_rate` / 12, rounded (rule 2).
- `minimum(balance, after_interest)`: the larger of `card_minimum_rate` × the balance
  before the month's interest (rounded: 9 314 kr gives 326 kr) and `card_minimum_floor`,
  or the whole balance after interest when that is smaller.
- `fixed_min(balance)`: the fixed amount's lowest value now (#163): the minimum on the
  balance as it stands (no interest yet) rounded up to the next `card_fixed_step`, at
  least one step. 10 943 kr gives 383 kr, so 400 kr; a balance of 0 gives 100 kr.
- `minimum_only(balance)`: how many bills and how much in total paying only the minimum
  takes, interest charged every month: 3 200 kr takes 13 bills and 3 606 kr (worked
  example 4, F3); 10 000 kr 51 and 15 508 kr (worked example 12).
"""

from decimal import Decimal
from typing import NamedTuple

from app.shared.engine.content_model import ConfigVersion
from app.shared.engine.rounding import round_half_up

MONTHS_PER_YEAR = 12
# A minimum-only payoff never runs longer than this: with a valid config the minimum is
# at least the floor or the whole balance, and it is above the interest, so a balance
# within reach of a card limit is paid off long before (10 000 kr takes 51 months).
PAYOFF_GUARD = 600


class Payoff(NamedTuple):
    """Paying only the minimum: the number of bills, the total paid and the interest."""

    months: int
    total: int
    interest: int


def monthly_interest(config: ConfigVersion, balance: int) -> int:
    """One month's interest on `balance` (rule 2); 0 on a balance of 0 or below."""
    if balance <= 0:
        return 0
    rate = config.figures.card_interest_rate.value
    return round_half_up(Decimal(balance) * rate / MONTHS_PER_YEAR)


def minimum(config: ConfigVersion, balance: int, after_interest: int) -> int:
    """Rule 5's minimum: the larger of the share of `balance` (before interest) and the
    floor, or `after_interest` (the whole balance after interest) when that is smaller."""
    figures = config.figures
    share = round_half_up(Decimal(balance) * figures.card_minimum_rate.value)
    return min(max(share, figures.card_minimum_floor.value), after_interest)


def fixed_min(config: ConfigVersion, balance: int) -> int:
    """The fixed amount's lowest value now: the minimum on `balance` (no interest yet)
    rounded up to the next step, never below one step."""
    step = config.figures.card_fixed_step.value
    now = minimum(config, balance, balance) if balance > 0 else 0
    return max(-(-now // step) * step, step)


def minimum_only(config: ConfigVersion, balance: int) -> Payoff:
    """Paying only the minimum on `balance` until it is 0: the bills, the total and the
    interest."""
    start = balance
    months = total = 0
    while balance > 0 and months < PAYOFF_GUARD:
        after = balance + monthly_interest(config, balance)
        paid = minimum(config, balance, after)
        balance = after - paid
        total += paid
        months += 1
    return Payoff(months=months, total=total, interest=total - start)
