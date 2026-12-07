"""German formats for amounts and months."""

from datetime import date
from decimal import Decimal

MINUS = "−"
NO_BREAK_SPACE = " "
MONTHS = (
    "Januar",
    "Februar",
    "März",
    "April",
    "Mai",
    "Juni",
    "Juli",
    "August",
    "September",
    "Oktober",
    "November",
    "Dezember",
)


def format_amount(amount: Decimal, *, show_plus: bool = False) -> str:
    """Return e.g. "−1.234,50 €". Use `show_plus` where income and expenses mix."""
    digits = f"{abs(amount):,.2f}".translate(str.maketrans(",.", ".,"))
    sign = MINUS if amount < 0 else "+" if show_plus and amount > 0 else ""
    return f"{sign}{digits}{NO_BREAK_SPACE}€"


def format_month(month: date) -> str:
    return f"{MONTHS[month.month - 1]} {month.year}"
