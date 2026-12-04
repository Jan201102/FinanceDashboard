"""Access to the ledger and correction of transfers."""

from collections.abc import Collection

from finance_dashboard.backend.application.ports import Repository
from finance_dashboard.backend.domain.accounts import Account
from finance_dashboard.backend.domain.categories import Assignment, Category
from finance_dashboard.backend.domain.ledger import LedgerEntry, create_ledger
from finance_dashboard.backend.domain.transactions import Transaction
from finance_dashboard.backend.domain.transfers import (
    TransferCorrection,
    find_transfers,
)


class LedgerService:
    def __init__(
        self,
        accounts: Repository[Account],
        transactions: Repository[Transaction],
        transfer_corrections: Repository[TransferCorrection],
        categories: Repository[Category],
        assignments: Repository[Assignment],
    ) -> None:
        self._accounts = accounts
        self._transactions = transactions
        self._transfer_corrections = transfer_corrections
        self._categories = categories
        self._assignments = assignments

    def entries(self, account_ids: Collection[str] | None = None) -> list[LedgerEntry]:
        """Return the entries of the given accounts, or of all accounts for None."""
        # Transfers can only be detected with the transactions of all accounts.
        transactions = self._transactions.load()
        transfer_ids = find_transfers(
            self._accounts.load(), transactions, self._transfer_corrections.load()
        )
        return [
            entry
            for entry in create_ledger(
                transactions, transfer_ids, self._assigned_categories()
            )
            if account_ids is None or entry.transaction.account_id in account_ids
        ]

    def set_transfer(self, transaction_ids: Collection[str], is_transfer: bool) -> None:
        """Override the detection for the given transactions (IMP-8)."""
        others = [
            correction
            for correction in self._transfer_corrections.load()
            if correction.transaction_id not in transaction_ids
        ]
        changed = [TransferCorrection(id_, is_transfer) for id_ in transaction_ids]
        self._transfer_corrections.save([*others, *changed])

    def _assigned_categories(self) -> dict[str, str]:
        """Return the category by transaction, without categories that do not exist."""
        category_ids = {category.id for category in self._categories.load()}
        return {
            assignment.transaction_id: assignment.category_id
            for assignment in self._assignments.load()
            if assignment.category_id in category_ids
        }
