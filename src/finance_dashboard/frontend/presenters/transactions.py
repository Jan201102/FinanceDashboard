"""Rows and columns of the transaction table (TRA-1)."""

from collections.abc import Collection, Iterable
from dataclasses import dataclass
from datetime import date

from finance_dashboard.backend.domain.accounts import Account
from finance_dashboard.backend.domain.categories import Category
from finance_dashboard.backend.domain.ledger import EntryKind, LedgerEntry
from finance_dashboard.backend.domain.statements import StatementTransaction
from finance_dashboard.frontend.design.formatting import format_amount
from finance_dashboard.frontend.presenters.categories import (
    SEVERAL_CATEGORIES_NAME,
    UNASSIGNED_NAME,
    CategoryChoice,
    category_choices,
)
from finance_dashboard.frontend.presenters.columns import CategoryMark, Column
from finance_dashboard.frontend.presenters.formatting import format_date

KIND_NAMES = {
    EntryKind.EXPENSE: "Ausgabe",
    EntryKind.INCOME: "Einnahme",
    EntryKind.TRANSFER: "Umbuchung",
    EntryKind.REFUND: "Erstattung",
    EntryKind.REPAYMENT: "Rückzahlung",
    EntryKind.DEDUCTION: "Abzug",
}


@dataclass(frozen=True)
class TransactionRow:
    entry: LedgerEntry
    account_name: str
    category_name: str
    """Empty for transfers, which have no category."""
    mark: CategoryMark | None

    @property
    def id(self) -> str:
        return self.entry.transaction.id

    @property
    def details(self) -> StatementTransaction:
        return self.entry.transaction.details

    @property
    def is_transfer(self) -> bool:
        return self.entry.kind is EntryKind.TRANSFER


# The columns needed most fit into the window. The others follow by scrolling.
TRANSACTION_COLUMNS: tuple[Column[TransactionRow], ...] = (
    Column(
        "Buchungstag",
        lambda row: format_date(row.details.booking_date),
        115,
        sort_key=lambda row: row.details.booking_date,
    ),
    Column(
        "Verrechnungsdatum",
        lambda row: settlement_text(row.entry),
        150,
        sort_key=lambda row: count_dates(row.entry)[0],
    ),
    Column("Name", lambda row: row.details.counterparty, 180),
    Column("Verwendungszweck", lambda row: " ".join(row.details.purpose.split()), 260),
    Column("Kategorie", lambda row: row.category_name, 190, mark=lambda row: row.mark),
    Column(
        "Betrag",
        lambda row: format_amount(row.details.amount, show_plus=True),
        110,
        sort_key=lambda row: row.details.amount,
        is_right_aligned=True,
        is_income=lambda row: row.entry.kind is EntryKind.INCOME,
    ),
    Column(
        "Eigener Anteil",
        lambda row: _own_part(row.entry),
        120,
        sort_key=lambda row: row.entry.own_amount,
        is_right_aligned=True,
    ),
    Column("Konto", lambda row: row.account_name, 120),
    Column("Art", lambda row: kind_name(row.entry), 140),
    Column(
        "Valuta",
        lambda row: format_date(row.details.value_date),
        100,
        sort_key=lambda row: row.details.value_date,
    ),
    Column("Buchungstext", lambda row: row.details.booking_text, 160),
    Column("IBAN", lambda row: row.details.counterparty_iban, 220),
    Column("Gläubiger-ID", lambda row: row.details.creditor_id, 180),
)


def describe_payment(entry: LedgerEntry) -> str:
    details = entry.transaction.details
    return (
        f"{format_amount(details.amount, show_plus=True)} von "
        f"{details.counterparty or 'unbekannt'} am {format_date(details.booking_date)}"
    )


def count_dates(entry: LedgerEntry) -> list[date]:
    """Return the days on which the entry counts, the earliest first. A refund
    counts on those of its purchases (ANA-5, TRA-5)."""
    return sorted({part.count_date for part in entry.parts})


def settlement_text(entry: LedgerEntry) -> str:
    days = count_dates(entry)
    return format_date(days[0]) if len(days) == 1 else "Mehrere Tage"


def kind_name(entry: LedgerEntry) -> str:
    name = KIND_NAMES[entry.kind]
    return f"{name} (geteilt)" if entry.is_shared else name


def _own_part(entry: LedgerEntry) -> str:
    """Show the own part only where sharing changes it, so the column is easy to scan."""
    if entry.own_amount == entry.transaction.details.amount or not entry.counts:
        return ""
    return format_amount(entry.own_amount, show_plus=True)


def booked_in(
    entries: Iterable[LedgerEntry], account_ids: Collection[str] | None
) -> list[LedgerEntry]:
    """Return the entries booked in the accounts, or all for None.

    Unlike in analyses, a refund appears in the account where it was booked.
    """
    return [
        entry
        for entry in entries
        if account_ids is None or entry.transaction.account_id in account_ids
    ]


def create_rows(
    entries: Iterable[LedgerEntry],
    accounts: Iterable[Account],
    categories: Iterable[Category],
) -> list[TransactionRow]:
    account_names = {account.id: account.name for account in accounts}
    choices = {choice.id: choice for choice in category_choices(categories)}
    return [
        TransactionRow(
            entry,
            account_names.get(entry.transaction.account_id, "Unbekanntes Konto"),
            *describe_category(entry, choices),
        )
        for entry in entries
    ]


def describe_category(
    entry: LedgerEntry, choices: dict[str, CategoryChoice]
) -> tuple[str, CategoryMark | None]:
    """Return the name and the mark of the category."""
    # A deduction counts for the categories of its incomes, but has none of its own.
    if entry.kind is EntryKind.DEDUCTION:
        return "", None
    if len(entry.category_ids) > 1:
        return SEVERAL_CATEGORIES_NAME, None
    if entry.category_id is not None:
        choice = choices[entry.category_id]
        return choice.full_name, CategoryMark(choice.color_slot)
    # A refund of an unassigned purchase counts as unassigned as well.
    if entry.is_unassigned or entry.kind is EntryKind.REFUND:
        return UNASSIGNED_NAME, CategoryMark(None)
    return "", None
