"""Columns of the account table and the texts shown before deleting an account."""

from datetime import date
from decimal import Decimal

from finance_dashboard.backend.application.account_service import AccountSummary
from finance_dashboard.frontend.design.formatting import format_amount
from finance_dashboard.frontend.presenters.columns import Column
from finance_dashboard.frontend.presenters.formatting import (
    format_date,
    format_transaction_count,
)

ACCOUNT_COLUMNS: tuple[Column[AccountSummary], ...] = (
    Column("Name", lambda summary: summary.account.name, 220),
    Column(
        "Kontostand",
        lambda s: format_amount(s.balance.amount) if s.balance else "unbekannt",
        120,
        sort_key=lambda s: s.balance.amount if s.balance else Decimal("-Infinity"),
        is_right_aligned=True,
    ),
    Column(
        "Stand vom",
        lambda s: format_date(s.balance.date) if s.balance else "",
        100,
        sort_key=lambda s: s.balance.date if s.balance else date.min,
    ),
    Column(
        "Umsätze",
        lambda summary: str(summary.transaction_count),
        90,
        sort_key=lambda summary: summary.transaction_count,
        is_right_aligned=True,
    ),
    Column("IBAN", lambda summary: summary.account.iban, 220),
)


def delete_question(summary: AccountSummary) -> str:
    return f"Konto „{summary.account.name}“ löschen?"


def delete_consequence(summary: AccountSummary) -> str:
    return (
        f"Damit löschst du auch {format_transaction_count(summary.transaction_count)} "
        "mit allen Zuordnungen. Das kann nicht rückgängig gemacht werden."
    )
