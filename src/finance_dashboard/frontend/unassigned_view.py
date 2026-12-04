"""View of all transactions without a category (TRA-3)."""

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from finance_dashboard.backend.application.account_service import AccountService
from finance_dashboard.backend.application.categorization_service import (
    CategorizationService,
)
from finance_dashboard.backend.application.category_service import CategoryService
from finance_dashboard.backend.application.ledger_service import LedgerService
from finance_dashboard.frontend.presenters.formatting import format_transaction_count
from finance_dashboard.frontend.presenters.transactions import create_rows
from finance_dashboard.frontend.transaction_table import TransactionTable


class UnassignedView(QWidget):
    data_changed = Signal()

    def __init__(
        self,
        accounts: AccountService,
        ledger: LedgerService,
        categories: CategoryService,
        categorization: CategorizationService,
    ) -> None:
        super().__init__()
        self._accounts = accounts
        self._ledger = ledger
        self._categories = categories

        self.count_label = QLabel()
        self.table = TransactionTable(categorization)
        self.table.data_changed.connect(self.data_changed)

        toolbar = QHBoxLayout()
        toolbar.addWidget(self.table.category_button)
        toolbar.addWidget(QLabel("Mehrere Umsätze wählen: Strg oder Umschalt halten."))
        toolbar.addStretch()
        toolbar.addWidget(self.count_label)
        layout = QVBoxLayout(self)
        layout.addLayout(toolbar)
        layout.addWidget(self.table)

    def refresh(self) -> None:
        entries = [entry for entry in self._ledger.entries() if entry.is_unassigned]
        categories = self._categories.categories()
        rows = create_rows(entries, self._accounts.accounts(), categories)
        self.table.show_transactions(rows, categories)
        self.count_label.setText(
            format_transaction_count(len(rows))
            if rows
            else "Alle Umsätze sind zugeordnet."
        )
