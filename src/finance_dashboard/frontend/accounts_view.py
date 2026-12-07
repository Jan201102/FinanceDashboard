"""View to manage accounts (IMP-1)."""

from functools import partial

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QAbstractItemView

from finance_dashboard.backend.application.account_service import AccountService
from finance_dashboard.frontend.account_dialog import AccountDialog
from finance_dashboard.frontend.design.controls import Button, Variant
from finance_dashboard.frontend.design.display import Card, EmptyState
from finance_dashboard.frontend.dialogs import confirm_delete, run_dialog, try_action
from finance_dashboard.frontend.presenters.accounts import (
    ACCOUNT_COLUMNS,
    delete_consequence,
    delete_question,
)
from finance_dashboard.frontend.table import RowTable
from finance_dashboard.frontend.view import View, row


class AccountsView(View):
    def __init__(self, service: AccountService) -> None:
        super().__init__("Konten")
        self.create_button = Button("Konto &anlegen", Variant.PRIMARY, "plus")
        self.set_main_action(self.create_button)
        self._service = service

        self.edit_button = Button("&Bearbeiten", icon="edit")
        self.delete_button = Button("&Löschen", icon="trash")
        self.table = RowTable(
            ACCOUNT_COLUMNS, row_id=lambda summary: summary.account.id
        )
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.enable_sorting(0, Qt.SortOrder.AscendingOrder)
        self.content_card = Card()
        self.content_card.add(row(self.edit_button, self.delete_button))
        self.content_card.add(self.table)
        self.empty_card = self._create_empty_card()
        self.body.addWidget(self.content_card)
        self.body.addWidget(self.empty_card)

        self.create_button.clicked.connect(self._create)
        self.edit_button.clicked.connect(self._edit)
        self.delete_button.clicked.connect(self._delete)
        self.table.doubleClicked.connect(self._edit)
        self.table.selectionModel().selectionChanged.connect(self._update_buttons)
        self._update_buttons()

    def refresh(self) -> None:
        summaries = self._service.summaries()
        self.table.set_rows(summaries)
        self.content_card.setVisible(bool(summaries))
        self.create_button.setVisible(bool(summaries))
        self.empty_card.setVisible(not summaries)
        self._update_buttons()

    def _create_empty_card(self) -> Card:
        button = Button("Konto anlegen", Variant.PRIMARY, "plus")
        button.clicked.connect(self._create)
        card = Card()
        card.add(
            EmptyState(
                "account",
                "Noch keine Konten",
                "Lege ein Konto an, um Umsätze zu importieren.",
                button,
            )
        )
        card.hide()
        return card

    def _update_buttons(self) -> None:
        has_selection = bool(self.table.selected_rows())
        self.edit_button.setEnabled(has_selection)
        self.delete_button.setEnabled(has_selection)

    def _create(self) -> None:
        if run_dialog(AccountDialog(self._service.create, None, self)):
            self.data_changed.emit()

    def _edit(self) -> None:
        # A double click with Ctrl deselects the row first.
        if not self.table.selected_rows():
            return
        (summary,) = self.table.selected_rows()
        save = partial(self._service.update, summary.account.id)
        if run_dialog(AccountDialog(save, summary.account, self)):
            self.data_changed.emit()

    def _delete(self) -> None:
        (summary,) = self.table.selected_rows()
        if confirm_delete(self, delete_question(summary), delete_consequence(summary)):
            try_action(self, partial(self._service.delete, summary.account.id))
            # Also after an error, because a part may have been deleted.
            self.data_changed.emit()
