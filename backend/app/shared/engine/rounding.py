"""Rule 2's one rounding function (AD-6). Pure.

Every exact result (`Decimal` or `Fraction`) becomes whole kroner or points here, half
up: 0.5 rounds away from zero (`ROUND_HALF_UP`). Story 3.1 moved it out of Story 2.7's
wellbeing code, so savings interest and rule 12 round the same way. The other roundings
Rule Set v1 names (down for caps, largest remainder for cause shares) stay where they
are used.
"""

import math
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction

_HALF = Fraction(1, 2)


def round_half_up(value: Decimal | Fraction) -> int:
    """`value` rounded to a whole number, 0.5 away from zero (rule 2)."""
    if isinstance(value, Decimal):
        return int(value.quantize(Decimal(1), rounding=ROUND_HALF_UP))
    if value < 0:
        return -math.floor(-value + _HALF)
    return math.floor(value + _HALF)
