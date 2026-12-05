"""The ledger says what each transaction means for the user's own finances.

Analyses and budgets use only ledger entries, never the imported amounts.
"""

from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass
from decimal import Decimal
from enum import Enum, auto

from finance_dashboard.backend.domain.transactions import Transaction


class EntryKind(Enum):
    EXPENSE = auto()
    INCOME = auto()
    TRANSFER = auto()
    REFUND = auto()


@dataclass(frozen=True)
class LedgerEntry:
    """The own amount is the signed part of the amount that counts for the user.

    The category is None for unassigned transactions and for transfers. A refund has
    the category and the account of its purchase.
    """

    transaction: Transaction
    kind: EntryKind
    category_id: str | None
    own_amount: Decimal
    purchase_account_id: str | None = None

    @property
    def account_id(self) -> str:
        """Return the account the entry counts for: that of the purchase for refunds."""
        return self.purchase_account_id or self.transaction.account_id

    @property
    def accepts_category(self) -> bool:
        """Whether the transaction can have a category of its own."""
        return self.kind in (EntryKind.EXPENSE, EntryKind.INCOME)

    @property
    def is_unassigned(self) -> bool:
        return self.accepts_category and self.category_id is None


def create_ledger(
    transactions: Iterable[Transaction],
    transfer_ids: Collection[str],
    categories: Mapping[str, str],
    purchases: Mapping[str, str],
) -> list[LedgerEntry]:
    """Create one entry per transaction. IDs of deleted transactions are ignored.

    The categories are the category IDs by transaction ID, the purchases the purchase
    IDs by refund ID.
    """
    transactions = list(transactions)
    accounts = {transaction.id: transaction.account_id for transaction in transactions}
    entries = []
    for transaction in transactions:
        purchase_id = purchases.get(transaction.id)
        if purchase_id in accounts:
            entries.append(
                LedgerEntry(
                    transaction,
                    EntryKind.REFUND,
                    categories.get(purchase_id),
                    transaction.details.amount,
                    purchase_account_id=accounts[purchase_id],
                )
            )
        else:
            is_transfer = transaction.id in transfer_ids
            category_id = categories.get(transaction.id)
            entries.append(_create_entry(transaction, is_transfer, category_id))
    return entries


def _create_entry(
    transaction: Transaction, is_transfer: bool, category_id: str | None
) -> LedgerEntry:
    amount = transaction.details.amount
    if is_transfer:
        return LedgerEntry(transaction, EntryKind.TRANSFER, None, Decimal(0))
    kind = EntryKind.EXPENSE if amount < 0 else EntryKind.INCOME
    return LedgerEntry(transaction, kind, category_id, amount)
