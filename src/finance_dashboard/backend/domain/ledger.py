"""The ledger says what each transaction means for the user's own finances.

Analyses and budgets use only ledger entries, never the imported amounts.
"""

from collections.abc import Collection, Iterable
from dataclasses import dataclass
from decimal import Decimal
from enum import Enum, auto

from finance_dashboard.backend.domain.transactions import Transaction


class EntryKind(Enum):
    EXPENSE = auto()
    INCOME = auto()
    TRANSFER = auto()


@dataclass(frozen=True)
class LedgerEntry:
    """The own amount is the signed part of the amount that counts for the user."""

    transaction: Transaction
    kind: EntryKind
    own_amount: Decimal


def create_ledger(
    transactions: Iterable[Transaction], transfer_ids: Collection[str]
) -> list[LedgerEntry]:
    """Create one entry per transaction. IDs of deleted transactions are ignored."""
    return [
        _create_entry(transaction, transaction.id in transfer_ids)
        for transaction in transactions
    ]


def _create_entry(transaction: Transaction, is_transfer: bool) -> LedgerEntry:
    amount = transaction.details.amount
    if is_transfer:
        return LedgerEntry(transaction, EntryKind.TRANSFER, Decimal(0))
    kind = EntryKind.EXPENSE if amount < 0 else EntryKind.INCOME
    return LedgerEntry(transaction, kind, amount)
