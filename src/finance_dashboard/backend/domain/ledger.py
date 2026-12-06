"""The ledger says what each transaction means for the user's own finances.

Analyses and budgets use only ledger entries, never the imported amounts.
"""

from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass, replace
from decimal import Decimal
from enum import Enum, auto

from finance_dashboard.backend.domain.transactions import Transaction


class EntryKind(Enum):
    EXPENSE = auto()
    INCOME = auto()
    TRANSFER = auto()
    REFUND = auto()
    REPAYMENT = auto()
    DEDUCTION = auto()


@dataclass(frozen=True)
class LedgerEntry:
    """The own amount is the signed part of the amount that counts for the user.

    The category is None for unassigned transactions, transfers, repayments and
    deductions. A refund has the category and the account of its purchase, a
    deduction the account of its incomes. Of a shared purchase, and of its refunds,
    only the part of the user counts.
    """

    transaction: Transaction
    kind: EntryKind
    category_id: str | None
    own_amount: Decimal
    original_account_id: str | None = None
    """The account of the purchase of a refund or of the incomes of a deduction."""
    is_shared: bool = False
    """Whether the user shared the purchase with a group."""
    has_deductions: bool = False
    """Whether deductions reduce the income."""
    is_linked: bool = False
    """Whether the user linked the transaction to another or to a group, which
    beats the detection of transfers."""

    @property
    def account_id(self) -> str:
        """Return the account the entry counts for, which differs for refunds and
        deductions."""
        return self.original_account_id or self.transaction.account_id

    @property
    def counts(self) -> bool:
        """Whether the entry counts as spending or income at all."""
        return self.kind not in (EntryKind.TRANSFER, EntryKind.REPAYMENT)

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
    own_amounts: Mapping[str, Decimal] | None = None,
    repayment_ids: Collection[str] = (),
    linked_ids: Collection[str] = (),
    deduction_accounts: Mapping[str, str] | None = None,
    deducted_ids: Collection[str] = (),
) -> list[LedgerEntry]:
    """Create one entry per transaction. IDs of deleted transactions are ignored.

    The categories are the category IDs by transaction ID, the purchases the purchase
    IDs by refund ID. The own amounts of shared purchases and their refunds replace the
    full amounts. Repayments count neither as income nor as spending (ANA-4). The
    linked IDs are those of all transactions the user linked to others. The deduction
    accounts are the accounts of the incomes by deduction ID, the deducted IDs those
    of the incomes that deductions reduce (ANA-8).
    """
    transactions = list(transactions)
    accounts = {transaction.id: transaction.account_id for transaction in transactions}
    entries = []
    for transaction in transactions:
        id_ = transaction.id
        amount = (own_amounts or {}).get(id_, transaction.details.amount)
        purchase_id = purchases.get(id_)
        if purchase_id in accounts:
            entry = LedgerEntry(
                transaction,
                EntryKind.REFUND,
                categories.get(purchase_id),
                amount,
                original_account_id=accounts[purchase_id],
            )
        elif id_ in (deduction_accounts or {}):
            entry = LedgerEntry(
                transaction,
                EntryKind.DEDUCTION,
                None,
                transaction.details.amount,
                original_account_id=(deduction_accounts or {})[id_],
            )
        elif id_ in repayment_ids:
            entry = LedgerEntry(transaction, EntryKind.REPAYMENT, None, Decimal(0))
        elif id_ in transfer_ids:
            entry = LedgerEntry(transaction, EntryKind.TRANSFER, None, Decimal(0))
        else:
            entry = LedgerEntry(
                transaction,
                _plain_kind(transaction),
                categories.get(id_),
                amount,
                is_shared=id_ in (own_amounts or {}),
                has_deductions=id_ in deducted_ids,
            )
        entries.append(replace(entry, is_linked=True) if id_ in linked_ids else entry)
    return entries


def _plain_kind(transaction: Transaction) -> EntryKind:
    return EntryKind.EXPENSE if transaction.details.amount < 0 else EntryKind.INCOME
