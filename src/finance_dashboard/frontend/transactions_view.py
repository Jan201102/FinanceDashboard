"""View of all transactions (TRA-1, TRA-2) with the correction of transfers (IMP-8)."""

from functools import partial

from PySide6.QtCore import Signal
from PySide6.QtGui import QAction

from finance_dashboard.backend.application.account_service import AccountService
from finance_dashboard.backend.application.categorization_service import (
    CategorizationService,
)
from finance_dashboard.backend.application.category_service import CategoryService
from finance_dashboard.backend.application.errors import InvalidInputError
from finance_dashboard.backend.application.ledger_service import LedgerService
from finance_dashboard.backend.application.ports import StorageError
from finance_dashboard.backend.application.refund_service import RefundService
from finance_dashboard.backend.domain.ledger import EntryKind
from finance_dashboard.frontend.account_filter import AccountFilter
from finance_dashboard.frontend.design.controls import Button, Menu, Variant
from finance_dashboard.frontend.design.display import Card, EmptyState, label
from finance_dashboard.frontend.design.theme import set_icon
from finance_dashboard.frontend.dialogs import run_dialog, show_problem, try_action
from finance_dashboard.frontend.presenters.formatting import format_transaction_count
from finance_dashboard.frontend.presenters.transactions import booked_in, create_rows
from finance_dashboard.frontend.refund_dialog import RefundDialog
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
        refunds: RefundService,
    ) -> None:
        super().__init__("Umsätze")
        self.import_button = Button("&Importieren", Variant.PRIMARY, "import")
        self.set_main_action(self.import_button)
        self._accounts = accounts
        self._ledger = ledger
        self._categories = categories
        self._refunds = refunds

        self.account_filter = AccountFilter()
        self.actions_button = Button("&Weitere Aktionen")
        self.actions_button.setMenu(Menu(parent=self.actions_button))
        self.actions_button.menu().setToolTipsVisible(True)
        self.mark_action = self._add_action("Als &Umbuchung markieren", "link")
        self.unmark_action = self._add_action("&Keine Umbuchung", "close")
        self.mark_action.setToolTip(TRANSFER_HINT)
        self.unmark_action.setToolTip(TRANSFER_HINT)
        self.actions_button.menu().addSeparator()
        self.link_refund_action = self._add_action(
            "Als &Erstattung verknüpfen …", "link"
        )
        self.unlink_refund_action = self._add_action("Erstattung &lösen", "close")
        self.count_label = label("", "muted")
        self.table = TransactionTable(categorization)
        self.content_card = self._create_content_card()
        self.empty_card = self._create_empty_card()
        self.body.addWidget(self.content_card)
        self.body.addWidget(self.empty_card)

        self.import_button.clicked.connect(self.import_requested)
        self.account_filter.selection_changed.connect(self._filter)
        self.mark_action.triggered.connect(lambda: self._set_transfer(True))
        self.unmark_action.triggered.connect(lambda: self._set_transfer(False))
        self.link_refund_action.triggered.connect(self._link_refund)
        self.unlink_refund_action.triggered.connect(self._unlink_refunds)
        self.table.data_changed.connect(self.data_changed)
        self.table.selectionModel().selectionChanged.connect(self._update_buttons)
        self._update_buttons()

    def refresh(self) -> None:
        accounts = self._accounts.accounts()
        self.account_filter.set_accounts(accounts)
        account_ids = self.account_filter.selected_ids()
        entries = booked_in(self._ledger.entries(), account_ids)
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
            self.actions_button,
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
        kinds = {row.entry.kind for row in rows}
        # Incoming transfers too, so that the user learns why they cannot be linked.
        refundable = (EntryKind.INCOME, EntryKind.REFUND, EntryKind.TRANSFER)
        self.mark_action.setEnabled(
            bool(kinds - {EntryKind.TRANSFER, EntryKind.REFUND})
        )
        self.unmark_action.setEnabled(EntryKind.TRANSFER in kinds)
        self.link_refund_action.setEnabled(
            len(rows) == 1
            and rows[0].entry.kind in refundable
            and rows[0].details.amount > 0
        )
        self.unlink_refund_action.setEnabled(EntryKind.REFUND in kinds)
        # Not all actions of the menu, because Qt considers separators enabled.
        actions = (
            self.mark_action,
            self.unmark_action,
            self.link_refund_action,
            self.unlink_refund_action,
        )
        self.actions_button.setEnabled(any(action.isEnabled() for action in actions))

    def _add_action(self, text: str, icon: str) -> QAction:
        action = QAction(text, self.actions_button.menu())
        set_icon(action, icon)
        self.actions_button.menu().addAction(action)
        return action

    def _set_transfer(self, is_transfer: bool) -> None:
        # Refunds keep their link. They are never transfers.
        rows = [
            row
            for row in self.table.selected_rows()
            if row.entry.kind is not EntryKind.REFUND
        ]
        changed_ids = {row.id for row in rows if row.is_transfer != is_transfer}
        change = partial(self._ledger.set_transfer, changed_ids, is_transfer)
        if try_action(self, change):
            self.data_changed.emit()

    def _link_refund(self) -> None:
        (row,) = self.table.selected_rows()
        try:
            candidates = self._refunds.candidates(row.id)
        except (InvalidInputError, StorageError) as error:
            show_problem(self, str(error))
            return
        if run_dialog(RefundDialog(self._refunds, row.entry, candidates, self)):
            self.data_changed.emit()

    def _unlink_refunds(self) -> None:
        refund_ids = [
            row.id
            for row in self.table.selected_rows()
            if row.entry.kind is EntryKind.REFUND
        ]
        for refund_id in refund_ids:
            if not try_action(self, partial(self._refunds.unlink, refund_id)):
                break
        self.data_changed.emit()
