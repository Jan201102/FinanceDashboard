"""GLS Bank CSV export "Umsatzanzeige" (2021 layout).

The file starts with information about the export, followed by the column header,
the transactions and the opening and closing balance. Amounts have no sign: the
last column contains S (Soll, money out) or H (Haben, money in).
"""

from decimal import Decimal

from finance_dashboard.backend.adapters.csv_statements import (
    Row,
    parse_amount,
    parse_date,
    parse_table,
    require_euro,
)
from finance_dashboard.backend.domain.statements import (
    Balance,
    Statement,
    StatementTransaction,
)

BOOKING_DATE = "Buchungstag"
VALUE_DATE = "Valuta"
COUNTERPARTY = "Empfänger/Zahlungspflichtiger"
IBAN = "IBAN"
PURPOSE = "Vorgang/Verwendungszweck"
REFERENCE = "Kundenreferenz"
CURRENCY = "Währung"
AMOUNT = "Umsatz"
DEBIT_CREDIT = ""
COLUMNS = [
    BOOKING_DATE,
    VALUE_DATE,
    "Auftraggeber/Zahlungsempfänger",
    COUNTERPARTY,
    "Konto-Nr.",
    IBAN,
    "BLZ",
    "BIC",
    PURPOSE,
    REFERENCE,
    CURRENCY,
    AMOUNT,
    DEBIT_CREDIT,
]
OPENING_BALANCE = "Anfangssaldo"
CLOSING_BALANCE = "Endsaldo"


class GlsBank2021Format:
    name = "GLS Bank (Umsatzanzeige, 2021)"

    def parse(self, content: bytes) -> Statement:
        rows = parse_table(content, "cp1252", COLUMNS, self.name, _parse_row)
        balances = {
            reference: entry for reference, entry in rows if isinstance(entry, Balance)
        }
        return Statement(
            transactions=tuple(
                entry for _, entry in rows if isinstance(entry, StatementTransaction)
            ),
            closing_balance=balances.get(CLOSING_BALANCE),
        )


def _parse_row(row: Row) -> tuple[str, StatementTransaction | Balance]:
    """Return the reference and the transaction or balance in the row."""
    booking_date = parse_date(row, BOOKING_DATE)
    amount = _parse_unsigned_amount(row)
    if _is_balance(row):
        return row[REFERENCE], Balance(amount, booking_date)
    return row[REFERENCE], StatementTransaction(
        booking_date=booking_date,
        value_date=parse_date(row, VALUE_DATE),
        amount=amount,
        counterparty=row[COUNTERPARTY],
        counterparty_iban=row[IBAN],
        purpose=row[PURPOSE],
    )


def _is_balance(row: Row) -> bool:
    return (
        row[REFERENCE] in (OPENING_BALANCE, CLOSING_BALANCE)
        and not row[VALUE_DATE]
        and not row[PURPOSE]
    )


def _parse_unsigned_amount(row: Row) -> Decimal:
    require_euro(row, CURRENCY)
    amount = parse_amount(row, AMOUNT)
    if row[AMOUNT].startswith("-"):
        raise ValueError(f"Betrag ohne Vorzeichen erwartet: „{row[AMOUNT]}“.")
    if row[DEBIT_CREDIT] not in ("S", "H"):
        raise ValueError(f"S oder H erwartet, „{row[DEBIT_CREDIT]}“ gefunden.")
    return -amount if row[DEBIT_CREDIT] == "S" else amount


FORMAT = GlsBank2021Format()
