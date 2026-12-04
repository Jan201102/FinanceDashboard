"""Accounts of the user and their balances."""

from collections.abc import Iterable
from dataclasses import dataclass

from finance_dashboard.backend.domain.statements import Balance
from finance_dashboard.backend.domain.transactions import Transaction


@dataclass(frozen=True)
class Account:
    """Any source of transactions. The IBAN is empty if unknown or not existing."""

    id: str
    name: str
    iban: str = ""


@dataclass(frozen=True)
class AccountBalance:
    """Latest known balance of an account. Each account has at most one."""

    account_id: str
    balance: Balance


def normalize_iban(iban: str) -> str:
    """Return the form in which IBANs can be compared."""
    return "".join(iban.split()).upper()


def current_balance(known: Balance, transactions: Iterable[Transaction]) -> Balance:
    """Add all transactions after the known balance of their account to it."""
    later = [
        transaction.details
        for transaction in transactions
        if transaction.details.booking_date > known.date
    ]
    return Balance(
        amount=known.amount + sum(details.amount for details in later),
        date=max([known.date, *(details.booking_date for details in later)]),
    )
