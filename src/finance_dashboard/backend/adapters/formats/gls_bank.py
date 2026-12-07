"""GLS Bank CSV export (current layout, seen in 2025).

The file starts with the column header. Amounts are signed, and every row contains
the balance after the booking. For card payments, the counterparty is the card
processor (e.g. DZ BANK AG) and the shop is only named in the purpose.
"""

from finance_dashboard.backend.adapters.csv_statements import (
    Row,
    parse_amount,
    parse_date,
    parse_table,
    require_euro,
)
from finance_dashboard.backend.domain.statements import (
    Balance,
    InvalidStatementError,
    Statement,
    StatementProblem,
    StatementTransaction,
)

ACCOUNT_IBAN = "IBAN Auftragskonto"
BOOKING_DATE = "Buchungstag"
VALUE_DATE = "Valutadatum"
COUNTERPARTY = "Name Zahlungsbeteiligter"
COUNTERPARTY_IBAN = "IBAN Zahlungsbeteiligter"
BOOKING_TEXT = "Buchungstext"
PURPOSE = "Verwendungszweck"
AMOUNT = "Betrag"
CURRENCY = "Waehrung"
BALANCE = "Saldo nach Buchung"
CREDITOR_ID = "Glaeubiger ID"
COLUMNS = [
    "Bezeichnung Auftragskonto",
    ACCOUNT_IBAN,
    "BIC Auftragskonto",
    "Bankname Auftragskonto",
    BOOKING_DATE,
    VALUE_DATE,
    COUNTERPARTY,
    COUNTERPARTY_IBAN,
    "BIC (SWIFT-Code) Zahlungsbeteiligter",
    BOOKING_TEXT,
    PURPOSE,
    AMOUNT,
    CURRENCY,
    BALANCE,
    "Bemerkung",
    "Gekennzeichneter Umsatz",
    CREDITOR_ID,
    "Mandatsreferenz",
]


class GlsBankFormat:
    """The columns differ between layouts of the export; the parsing does not."""

    def __init__(self, name: str, columns: list[str]) -> None:
        self.name = name
        self._columns = columns

    def parse(self, content: bytes) -> Statement:
        rows = parse_table(content, "utf-8-sig", self._columns, self.name, _parse_row)
        account_ibans = {account_iban for account_iban, _, _ in rows}
        if len(account_ibans) > 1:
            raise InvalidStatementError(
                [StatementProblem(None, "Die Datei enthält mehrere Konten.")]
            )
        return Statement(
            transactions=tuple(transaction for _, transaction, _ in rows),
            closing_balance=_closing_balance([balance for _, _, balance in rows]),
            account_iban=next(iter(account_ibans), ""),
        )


def _parse_row(row: Row) -> tuple[str, StatementTransaction, Balance]:
    """Return the account IBAN, the transaction and the balance after it."""
    require_euro(row, CURRENCY)
    transaction = StatementTransaction(
        booking_date=parse_date(row, BOOKING_DATE),
        value_date=parse_date(row, VALUE_DATE),
        amount=parse_amount(row, AMOUNT),
        counterparty=row[COUNTERPARTY],
        counterparty_iban=row[COUNTERPARTY_IBAN],
        purpose=row[PURPOSE],
        booking_text=row[BOOKING_TEXT],
        creditor_id=row[CREDITOR_ID],
    )
    balance = Balance(parse_amount(row, BALANCE), transaction.booking_date)
    return row[ACCOUNT_IBAN], transaction, balance


def _closing_balance(balances: list[Balance]) -> Balance | None:
    """Return the latest balance.

    The bank lists the newest booking first. This is also assumed if all bookings
    have the same date.
    """
    if not balances:
        return None
    is_oldest_first = balances[0].date < balances[-1].date
    return balances[-1] if is_oldest_first else balances[0]


FORMAT = GlsBankFormat("GLS Bank", COLUMNS)
