"""View to manage accounts (IMP-1)."""

from functools import partial

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from finance_dashboard.backend.application.account_service import AccountService
from finance_dashboard.frontend.account_dialog import AccountDialog
from finance_dashboard.frontend.dialogs import confirm, run_dialog, try_action
from finance_dashboard.frontend.presenters.accounts import (
    ACCOUNT_COLUMNS,
    delete_question,
)
from finance_dashboard.frontend.table import RowTable


class AccountsView(QWidget):
    data_changed = Signal()

    def __init__(self, service: AccountService) -> None:
        super().__init__()
        self._service = service

        self.create_button = QPushButton("&Neues Konto …")
        self.edit_button = QPushButton("&Bearbeiten …")
        self.delete_button = QPushButton("&Löschen …")
        self.empty_label = QLabel("Noch keine Konten. Legen Sie zuerst ein Konto an.")
        self.table = RowTable(
            ACCOUNT_COLUMNS, row_id=lambda summary: summary.account.id
        )
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.enable_sorting(0, Qt.SortOrder.AscendingOrder)

        self.create_button.clicked.connect(self._create)
        self.edit_button.clicked.connect(self._edit)
        self.delete_button.clicked.connect(self._delete)
        self.table.doubleClicked.connect(self._edit)
        self.table.selectionModel().selectionChanged.connect(self._update_buttons)

        buttons = QHBoxLayout()
        for button in (self.create_button, self.edit_button, self.delete_button):
            buttons.addWidget(button)
        buttons.addStretch()
        layout = QVBoxLayout(self)
        layout.addLayout(buttons)
        layout.addWidget(self.empty_label)
        layout.addWidget(self.table)
        self._update_buttons()

    def refresh(self) -> None:
        summaries = self._service.summaries()
        self.table.set_rows(summaries)
        self.empty_label.setVisible(not summaries)
        self._update_buttons()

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
        delete = partial(self._service.delete, summary.account.id)
        if confirm(self, delete_question(summary)):
            try_action(self, delete)
            # Also after an error, because a part may have been deleted.
            self.data_changed.emit()
