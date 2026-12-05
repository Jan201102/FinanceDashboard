"""View of all transactions (TRA-1, TRA-2) with the correction of transfers (IMP-8)."""

from functools import partial

from PySide6.QtCore import Signal

from finance_dashboard.backend.application.account_service import AccountService
from finance_dashboard.backend.application.categorization_service import (
    CategorizationService,
)
from finance_dashboard.backend.application.category_service import CategoryService
from finance_dashboard.backend.application.ledger_service import LedgerService
from finance_dashboard.frontend.account_filter import AccountFilter
from finance_dashboard.frontend.design.controls import Button, Variant
from finance_dashboard.frontend.design.display import Card, EmptyState, label
from finance_dashboard.frontend.dialogs import try_action
from finance_dashboard.frontend.presenters.formatting import format_transaction_count
from finance_dashboard.frontend.presenters.transactions import create_rows
from finance_dashboard.frontend.transaction_table import TransactionTable
from finance_dashboard.frontend.view import View, row

# As a paragraph, because Qt does not wrap tooltips without markup.
TRANSFER_HINT = (
    "<p>Eine Umbuchung ist eine Überweisung zwischen deinen eigenen Konten, auch bei "
    "verschiedenen Banken. Sie zählt weder als Einnahme noch als Ausgabe.</p>"
)


class TransactionsView(View):
    import_requested = Signal()

    def __init__(
        self,
        accounts: AccountService,
        ledger: LedgerService,
        categories: CategoryService,
        categorization: CategorizationService,
    ) -> None:
        super().__init__("Umsätze")
        self.import_button = Button("&Importieren", Variant.PRIMARY, "import")
        self.set_main_action(self.import_button)
        self._accounts = accounts
        self._ledger = ledger
        self._categories = categories

        self.account_filter = AccountFilter()
        self.mark_button = Button("Als &Umbuchung markieren")
        self.unmark_button = Button("&Keine Umbuchung")
        self.mark_button.setToolTip(TRANSFER_HINT)
        self.unmark_button.setToolTip(TRANSFER_HINT)
        self.count_label = label("", "muted")
        self.table = TransactionTable(categorization)
        self.content_card = self._create_content_card()
        self.empty_card = self._create_empty_card()
        self.body.addWidget(self.content_card)
        self.body.addWidget(self.empty_card)

        self.import_button.clicked.connect(self.import_requested)
        self.account_filter.selection_changed.connect(self._filter)
        self.mark_button.clicked.connect(lambda: self._set_transfer(True))
        self.unmark_button.clicked.connect(lambda: self._set_transfer(False))
        self.table.data_changed.connect(self.data_changed)
        self.table.selectionModel().selectionChanged.connect(self._update_buttons)
        self._update_buttons()

    def refresh(self) -> None:
        accounts = self._accounts.accounts()
        self.account_filter.set_accounts(accounts)
        account_ids = self.account_filter.selected_ids()
        entries = self._ledger.entries(account_ids)
        categories = self._categories.categories()
        rows = create_rows(entries, accounts, categories)
        self.table.show_transactions(rows, categories)
        self.count_label.setText(format_transaction_count(len(rows)))
        self._update_buttons()

        has_content = bool(rows or account_ids)
        self.content_card.setVisible(has_content)
        self.import_button.setVisible(has_content)
        self.empty_card.setVisible(not has_content)

    def _create_content_card(self) -> Card:
        toolbar = row(
            self.account_filter,
            self.table.category_button,
            self.mark_button,
            self.unmark_button,
        )
        toolbar.addWidget(self.count_label)
        card = Card()
        card.add(toolbar)
        card.add(self.table)
        return card

    def _create_empty_card(self) -> Card:
        button = Button("Importieren", Variant.PRIMARY, "import")
        button.clicked.connect(self.import_requested)
        card = Card()
        card.add(
            EmptyState(
                "import",
                "Noch keine Umsätze",
                "Importiere einen Kontoauszug als CSV-Datei.",
                button,
            )
        )
        card.hide()
        return card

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
