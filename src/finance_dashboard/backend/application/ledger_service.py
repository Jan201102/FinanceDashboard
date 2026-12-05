"""Access to the ledger and correction of transfers."""

from collections.abc import Collection

from finance_dashboard.backend.application.errors import InvalidInputError
from finance_dashboard.backend.application.ports import Repository
from finance_dashboard.backend.domain.accounts import Account
from finance_dashboard.backend.domain.categories import Assignment, Category
from finance_dashboard.backend.domain.ledger import LedgerEntry, create_ledger
from finance_dashboard.backend.domain.refunds import (
    Refund,
    purchases_by_refund,
    valid_refunds,
)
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
        refunds: Repository[Refund],
    ) -> None:
        self._accounts = accounts
        self._transactions = transactions
        self._transfer_corrections = transfer_corrections
        self._categories = categories
        self._assignments = assignments
        self._refunds = refunds

    def entries(self, account_ids: Collection[str] | None = None) -> list[LedgerEntry]:
        """Return the entries that count for the given accounts, or for all for None.

        A refund counts for the account of its purchase, wherever it was booked.
        """
        # Transfers can only be detected with the transactions of all accounts.
        transactions = self._transactions.load()
        refunds = self._valid_refunds(transactions)
        transfer_ids = find_transfers(
            self._accounts.load(),
            transactions,
            self._transfer_corrections.load(),
            linked_ids=_linked_ids(refunds),
        )
        ledger = create_ledger(
            transactions,
            transfer_ids,
            categories=self._assigned_categories(),
            purchases=purchases_by_refund(refunds),
        )
        return [
            entry
            for entry in ledger
            if account_ids is None or entry.account_id in account_ids
        ]

    def set_transfer(self, transaction_ids: Collection[str], is_transfer: bool) -> None:
        """Override the detection for the given transactions (IMP-8)."""
        linked_ids = _linked_ids(self._valid_refunds(self._transactions.load()))
        if is_transfer and not linked_ids.isdisjoint(transaction_ids):
            raise InvalidInputError(
                "Ein Kauf mit Erstattung kann keine Umbuchung sein. Löse zuerst bei "
                "der Erstattung die Verknüpfung."
            )
        others = [
            correction
            for correction in self._transfer_corrections.load()
            if correction.transaction_id not in transaction_ids
        ]
        changed = [TransferCorrection(id_, is_transfer) for id_ in transaction_ids]
        self._transfer_corrections.save([*others, *changed])

    def _valid_refunds(self, transactions: tuple[Transaction, ...]) -> list[Refund]:
        return valid_refunds(self._refunds.load(), {t.id for t in transactions})

    def _assigned_categories(self) -> dict[str, str]:
        """Return the category by transaction, without categories that do not exist."""
        category_ids = {category.id for category in self._categories.load()}
        return {
            assignment.transaction_id: assignment.category_id
            for assignment in self._assignments.load()
            if assignment.category_id in category_ids
        }


def _linked_ids(refunds: list[Refund]) -> set[str]:
    return {id_ for refund in refunds for id_ in refund.transaction_ids}
