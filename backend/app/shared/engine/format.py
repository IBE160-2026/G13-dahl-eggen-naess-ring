"""The one formatting function for game text (AD-13). Pure.

Money text comes only from `format_kroner`: U+00A0 between groups of three, U+2212 for
minus, and «kr» after the number; `format_signed_kroner` adds «+» to a flow that isn't
negative («+12 kr rente», Story 3.1). Wellbeing points come from `format_points` («+4»,
«−2», Story 2.7), a yearly rate from `format_percent` («2,87 %», Story 3.1), and the
player's age from `format_age` («16 år»: the calendar's meta and a message row, #348).
`render` fills a content template's placeholders from named, already formatted
parameters. Month names are engine constants too: content never writes a month name or a
year (AD-7, AD-13).
"""

import re
from collections.abc import Mapping
from decimal import Decimal

NBSP = "\u00a0"  # no-break space, the group separator
MINUS = "\u2212"  # minus sign
_PLACEHOLDER = re.compile(r"\{([a-z][a-z0-9_]*)\}")

# The calendar's month names, January first: the timeline's heading and its 12 labels.
MONTH_NAMES: tuple[str, ...] = (
    "Januar",
    "Februar",
    "Mars",
    "April",
    "Mai",
    "Juni",
    "Juli",
    "August",
    "September",
    "Oktober",
    "November",
    "Desember",
)
MONTH_LABELS: tuple[str, ...] = (
    "jan",
    "feb",
    "mar",
    "apr",
    "mai",
    "jun",
    "jul",
    "aug",
    "sep",
    "okt",
    "nov",
    "des",
)


def format_age(years: int) -> str:
    """The player's age in whole years: `16` → «16 år»."""
    if isinstance(years, bool) or not isinstance(years, int):
        raise TypeError("an age is a whole number of years (int)")
    return f"{years} år"


def format_kroner(amount: int) -> str:
    """`100000` → «100 000 kr», `-1500` → «−1 500 kr» (with U+00A0 and U+2212)."""
    if isinstance(amount, bool) or not isinstance(amount, int):
        raise TypeError("an amount is a whole number of kroner (int)")
    digits = f"{abs(amount):,}".replace(",", NBSP)
    sign = MINUS if amount < 0 else ""
    return f"{sign}{digits}{NBSP}kr"


def format_signed_kroner(amount: int) -> str:
    """A flow with its sign: `12` → «+12 kr», `0` → «+0 kr», `-5` → «−5 kr»."""
    text = format_kroner(amount)
    return text if amount < 0 else f"+{text}"


def format_month(month: int, *, open_month: int | None = None, start_year: int = 0) -> str:
    """Game month `month`'s name in running text, «mars». Given the open month, it adds
    the calendar year when `month` lies in another year than the open month («mars
    2026», counted from config's `start_year`), so an earlier year's month never reads as
    this year's (Story 9.1)."""
    name = MONTH_NAMES[(month - 1) % 12].lower()
    year = (month - 1) // 12
    if open_month is None or year == (open_month - 1) // 12:
        return name
    return f"{name} {start_year + year}"


def format_percent(rate: Decimal) -> str:
    """A rate as a percentage with a decimal comma: `Decimal("0.0287")` → «2,87 %»
    (U+00A0 before the sign), `Decimal("0.03")` → «3 %»."""
    if not isinstance(rate, Decimal):
        raise TypeError("a rate is a Decimal")
    digits = format((rate * 100).normalize(), "f").replace(".", ",")
    return f"{digits}{NBSP}%"


def format_points(points: int) -> str:
    """Signed wellbeing points: `4` → «+4», `-2` → «−2» (U+2212), `0` → «0»."""
    if isinstance(points, bool) or not isinstance(points, int):
        raise TypeError("points are a whole number (int)")
    if points > 0:
        return f"+{points}"
    if points < 0:
        return f"{MINUS}{-points}"
    return "0"


def render(template: str, params: Mapping[str, str]) -> str:
    """The template with each `{name}` replaced by `params[name]`.

    The content check makes sure a template uses only the placeholders its kind
    supplies, so a missing parameter is a bug and raises `KeyError`.
    """
    return _PLACEHOLDER.sub(lambda match: params[match.group(1)], template)
