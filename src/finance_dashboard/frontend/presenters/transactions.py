"""Rows and columns of the transaction table (TRA-1)."""

from collections.abc import Iterable
from dataclasses import dataclass

from finance_dashboard.backend.domain.accounts import Account
from finance_dashboard.backend.domain.categories import Category
from finance_dashboard.backend.domain.ledger import EntryKind, LedgerEntry
from finance_dashboard.backend.domain.statements import StatementTransaction
from finance_dashboard.frontend.presenters.categories import (
    UNASSIGNED_NAME,
    category_choices,
)
from finance_dashboard.frontend.presenters.columns import Column
from finance_dashboard.frontend.presenters.formatting import format_amount, format_date

KIND_NAMES = {
    EntryKind.EXPENSE: "Ausgabe",
    EntryKind.INCOME: "Einnahme",
    EntryKind.TRANSFER: "Umbuchung",
}


@dataclass(frozen=True)
class TransactionRow:
    entry: LedgerEntry
    account_name: str
    category_name: str
    """Empty for transfers, which have no category."""

    @property
    def id(self) -> str:
        return self.entry.transaction.id

    @property
    def details(self) -> StatementTransaction:
        return self.entry.transaction.details

    @property
    def is_transfer(self) -> bool:
        return self.entry.kind is EntryKind.TRANSFER


TRANSACTION_COLUMNS: tuple[Column[TransactionRow], ...] = (
    Column(
        "Buchungstag",
        lambda row: format_date(row.details.booking_date),
        100,
        sort_key=lambda row: row.details.booking_date,
    ),
    Column(
        "Valuta",
        lambda row: format_date(row.details.value_date),
        100,
        sort_key=lambda row: row.details.value_date,
    ),
    Column("Konto", lambda row: row.account_name, 120),
    Column("Name", lambda row: row.details.counterparty, 180),
    Column("Verwendungszweck", lambda row: " ".join(row.details.purpose.split()), 300),
    Column(
        "Betrag",
        lambda row: format_amount(row.details.amount),
        110,
        sort_key=lambda row: row.details.amount,
        is_right_aligned=True,
    ),
    Column("Kategorie", lambda row: row.category_name, 180),
    Column("Art", lambda row: KIND_NAMES[row.entry.kind], 90),
    Column("Buchungstext", lambda row: row.details.booking_text, 140),
    Column("IBAN", lambda row: row.details.counterparty_iban, 190),
    Column("Gläubiger-ID", lambda row: row.details.creditor_id, 160),
)


def create_rows(
    entries: Iterable[LedgerEntry],
    accounts: Iterable[Account],
    categories: Iterable[Category],
) -> list[TransactionRow]:
    account_names = {account.id: account.name for account in accounts}
    category_names = {c.id: c.full_name for c in category_choices(categories)}
    return [
        TransactionRow(
            entry,
            account_names.get(entry.transaction.account_id, "Unbekanntes Konto"),
            _category_name(entry, category_names),
        )
        for entry in entries
    ]


def _category_name(entry: LedgerEntry, names: dict[str, str]) -> str:
    if entry.category_id is not None:
        return names[entry.category_id]
    return UNASSIGNED_NAME if entry.is_unassigned else ""
