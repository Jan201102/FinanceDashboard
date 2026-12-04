"""German format of amounts, dates and counts, and the order of texts."""

import re
from datetime import date
from decimal import Decimal
from unicodedata import normalize

AMOUNT_PATTERN = re.compile(r"[+-]?([0-9]{1,3}(\.[0-9]{3})+|[0-9]+)(,[0-9]{1,2})?")


def format_amount(amount: Decimal) -> str:
    """Format an amount such as -1.234,56 €."""
    return f"{amount:,.2f} €".translate(str.maketrans(",.", ".,"))


def format_date(day: date) -> str:
    return day.strftime("%d.%m.%Y")


def format_transaction_count(count: int) -> str:
    return "1 Umsatz" if count == 1 else f"{count} Umsätze"


def text_sort_key(text: str) -> str:
    """Return the key to sort ä as a, and not after z."""
    return normalize("NFD", text.casefold())


def parse_amount(text: str) -> Decimal | None:
    """Parse an amount entered by the user. Return None if it is invalid."""
    text = text.replace("€", "").strip()
    if not AMOUNT_PATTERN.fullmatch(text):
        return None
    return Decimal(text.replace(".", "").replace(",", "."))
