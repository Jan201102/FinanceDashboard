"""Trade Republic CSV export of transactions (layout seen in 2026).

The file is comma-separated and starts with the column header. Amounts are signed, in
euros and have six decimal places. Card payments abroad also contain the original
currency, but are booked in euros. The export contains no balance.

Only the layout of one export of the user is known: all rows were in the account
DEFAULT, in the categories CASH and TRADING, and none had fees or taxes. Other rows
are rejected instead of guessed.
"""

import re
from datetime import date, datetime
from decimal import Decimal

from finance_dashboard.backend.adapters.csv_statements import (
    Row,
    parse_table,
    require_euro,
)
from finance_dashboard.backend.domain.statements import (
    Statement,
    StatementTransaction,
)

DATE = "date"
ACCOUNT_TYPE = "account_type"
CATEGORY = "category"
TYPE = "type"
NAME = "name"
AMOUNT = "amount"
FEE = "fee"
TAX = "tax"
CURRENCY = "currency"
DESCRIPTION = "description"
COUNTERPARTY = "counterparty_name"
COUNTERPARTY_IBAN = "counterparty_iban"
COLUMNS = [
    "datetime",
    DATE,
    ACCOUNT_TYPE,
    CATEGORY,
    TYPE,
    "asset_class",
    NAME,
    "symbol",
    "shares",
    "price",
    AMOUNT,
    FEE,
    TAX,
    CURRENCY,
    "original_amount",
    "original_currency",
    "fx_rate",
    DESCRIPTION,
    "transaction_id",
    COUNTERPARTY,
    COUNTERPARTY_IBAN,
    "payment_reference",
    "mcc_code",
]
AMOUNT_PATTERN = re.compile(r"-?[0-9]+(\.[0-9]+)?")
CENT = Decimal("0.01")
KNOWN_CATEGORIES = ("CASH", "TRADING")


class TradeRepublicFormat:
    name = "Trade Republic"

    def parse(self, content: bytes) -> Statement:
        transactions = parse_table(
            content, "utf-8-sig", COLUMNS, self.name, _parse_row, delimiter=","
        )
        return Statement(transactions=tuple(transactions), closing_balance=None)


def _parse_row(row: Row) -> StatementTransaction:
    require_euro(row, CURRENCY)
    if row[ACCOUNT_TYPE] != "DEFAULT" or row[CATEGORY] not in KNOWN_CATEGORIES:
        raise ValueError(
            f"Umsätze im Bereich „{row[ACCOUNT_TYPE]}“/„{row[CATEGORY]}“ werden "
            "noch nicht unterstützt."
        )
    # It is unknown whether the amount contains fees and taxes.
    for column in (FEE, TAX):
        if row[column] and _parse_amount(row, column) != 0:
            raise ValueError(
                "Umsätze mit Gebühren oder Steuern werden noch nicht unterstützt."
            )
    day = _parse_date(row)
    return StatementTransaction(
        booking_date=day,
        value_date=day,
        amount=_parse_amount(row, AMOUNT),
        counterparty=row[COUNTERPARTY] or row[NAME],
        counterparty_iban=row[COUNTERPARTY_IBAN],
        purpose=row[DESCRIPTION],
        booking_text=row[TYPE],
    )


def _parse_date(row: Row) -> date:
    """Return the date shown in the app, which can differ from the UTC time."""
    try:
        return datetime.strptime(row[DATE], "%Y-%m-%d").date()
    except ValueError:
        raise ValueError(f"Ungültiges Datum in „{DATE}“: „{row[DATE]}“.") from None


def _parse_amount(row: Row, column: str) -> Decimal:
    """Parse an amount such as -19.320000 and return it in whole cents."""
    text = row[column]
    if not AMOUNT_PATTERN.fullmatch(text):
        raise ValueError(f"Ungültiger Betrag in „{column}“: „{text}“.")
    amount = Decimal(text)
    if amount != amount.quantize(CENT):
        raise ValueError(f"Betrag mit Bruchteilen eines Cents in „{column}“: „{text}“.")
    return amount.quantize(CENT)


FORMAT = TradeRepublicFormat()
