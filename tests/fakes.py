"""Made-up data and replacements for the adapters."""

from datetime import date
from decimal import Decimal

from finance_dashboard.backend.application.ports import StorageError
from finance_dashboard.backend.domain.statements import StatementTransaction
from finance_dashboard.backend.domain.transactions import Transaction


class InMemoryRepository:
    def __init__(self, *items):
        self.items = items
        self.is_damaged = False
        self.fails_to_save = False

    def load(self):
        if self.is_damaged:
            raise StorageError("test.csv, Zeile 2: Beschädigt.")
        return self.items

    def save(self, items):
        if self.fails_to_save:
            raise StorageError("test.csv: Nicht gespeichert.")
        self.items = tuple(items)


def details(amount="-10.00", day=15, month=8, iban="", purpose="Einkauf", year=2025):
    return StatementTransaction(
        booking_date=date(year, month, day),
        value_date=date(year, month, day),
        amount=Decimal(amount),
        counterparty="Bäckerei Beispiel",
        counterparty_iban=iban,
        purpose=purpose,
    )


def transaction(id_, account_id="giro", **values):
    return Transaction(id_, account_id, details(**values))
