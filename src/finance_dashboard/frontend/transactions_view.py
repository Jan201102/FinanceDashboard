"""View of all transactions (TRA-1) with the correction of transfers (IMP-8)."""

from functools import partial

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from finance_dashboard.backend.application.account_service import AccountService
from finance_dashboard.backend.application.ledger_service import LedgerService
from finance_dashboard.frontend.account_filter import AccountFilter
from finance_dashboard.frontend.dialogs import try_action
from finance_dashboard.frontend.presenters.formatting import format_transaction_count
from finance_dashboard.frontend.presenters.transactions import (
    TRANSACTION_COLUMNS,
    create_rows,
)
from finance_dashboard.frontend.table import RowTable


class TransactionsView(QWidget):
    data_changed = Signal()
    import_requested = Signal()

    def __init__(self, accounts: AccountService, ledger: LedgerService) -> None:
        super().__init__()
        self._accounts = accounts
        self._ledger = ledger

        self.import_button = QPushButton("&Importieren …")
        self.account_filter = AccountFilter()
        self.mark_button = QPushButton("Als &Umbuchung markieren")
        self.unmark_button = QPushButton("&Keine Umbuchung")
        self.count_label = QLabel()
        self.table = RowTable(TRANSACTION_COLUMNS, row_id=lambda row: row.id)
        self.table.enable_sorting(0, Qt.SortOrder.DescendingOrder)

        self.import_button.clicked.connect(self.import_requested)
        self.account_filter.selection_changed.connect(self._filter)
        self.mark_button.clicked.connect(lambda: self._set_transfer(True))
        self.unmark_button.clicked.connect(lambda: self._set_transfer(False))
        self.table.selectionModel().selectionChanged.connect(self._update_buttons)

        toolbar = QHBoxLayout()
        toolbar.addWidget(self.import_button)
        toolbar.addWidget(QLabel("Konten:"))
        toolbar.addWidget(self.account_filter)
        toolbar.addWidget(self.mark_button)
        toolbar.addWidget(self.unmark_button)
        toolbar.addStretch()
        toolbar.addWidget(self.count_label)
        layout = QVBoxLayout(self)
        layout.addLayout(toolbar)
        layout.addWidget(self.table)
        self._update_buttons()

    def refresh(self) -> None:
        accounts = self._accounts.accounts()
        self.account_filter.set_accounts(accounts)
        account_ids = self.account_filter.selected_ids()
        entries = self._ledger.entries(account_ids)
        self.table.set_rows(create_rows(entries, accounts))
        if entries or account_ids:
            self.count_label.setText(format_transaction_count(len(entries)))
        else:
            self.count_label.setText("Noch keine Umsätze. Importieren Sie eine Datei.")
        self._update_buttons()

    def _filter(self) -> None:
        try_action(self, self.refresh)

    def _update_buttons(self) -> None:
        rows = self.table.selected_rows()
        self.mark_button.setEnabled(any(not row.is_transfer for row in rows))
        self.unmark_button.setEnabled(any(row.is_transfer for row in rows))

    def _set_transfer(self, is_transfer: bool) -> None:
        rows = self.table.selected_rows()
        changed_ids = {row.id for row in rows if row.is_transfer != is_transfer}
        change = partial(self._ledger.set_transfer, changed_ids, is_transfer)
        if try_action(self, change):
            self.data_changed.emit()
