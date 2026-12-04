"""Imported transactions."""

from collections import Counter
from collections.abc import Hashable, Iterable
from dataclasses import dataclass
from typing import Protocol

from finance_dashboard.backend.domain.statements import StatementTransaction


@dataclass(frozen=True)
class Transaction:
    """A transaction of an account. The details are the imported data and never change.

    Everything the user adds, such as a category, refers to the ID (TRA-2).
    """

    id: str
    account_id: str
    details: StatementTransaction


class TransactionLink(Protocol):
    """Data of the user that refers to transactions and is deleted with them."""

    @property
    def transaction_ids(self) -> tuple[str, ...]: ...


@dataclass(frozen=True)
class LabeledTransaction:
    """A transaction with the category that the user set by hand."""

    transaction: Transaction
    category_id: str


def find_duplicates(
    existing: Iterable[StatementTransaction], imported: Iterable[StatementTransaction]
) -> list[bool]:
    """Return for each imported transaction whether the account already has it.

    Identical transactions can be genuine. Only as many of them are duplicates as the
    account already has (IMP-5).
    """
    unmatched = Counter(_identity(details) for details in existing)
    duplicates = []
    for details in imported:
        identity = _identity(details)
        is_duplicate = unmatched[identity] > 0
        if is_duplicate:
            unmatched[identity] -= 1
        duplicates.append(is_duplicate)
    return duplicates


def _identity(details: StatementTransaction) -> Hashable:
    """Return the fields that identify a transaction in overlapping exports.

    Changing them makes stored transactions look new when they are imported again.
    """
    return (
        details.booking_date,
        details.value_date,
        details.amount,
        details.counterparty,
        details.counterparty_iban,
        details.purpose,
    )
