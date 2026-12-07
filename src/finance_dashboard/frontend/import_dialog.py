"""Dialog to import a bank export with a preview (IMP-2)."""

from collections.abc import Sequence
from functools import partial
from pathlib import Path

from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLineEdit,
    QVBoxLayout,
    QWidget,
)

from finance_dashboard.backend.application.import_service import ImportService
from finance_dashboard.backend.domain.accounts import Account
from finance_dashboard.backend.domain.statements import Balance
from finance_dashboard.frontend.background import BackgroundTask
from finance_dashboard.frontend.design.controls import (
    Button,
    ComboBox,
    DateEdit,
    FormField,
)
from finance_dashboard.frontend.design.display import Level, label
from finance_dashboard.frontend.design.formatting import format_amount
from finance_dashboard.frontend.design.tokens import Space
from finance_dashboard.frontend.dialogs import ActionDialog, try_action
from finance_dashboard.frontend.message_area import MessageArea
from finance_dashboard.frontend.presenters.formatting import parse_amount
from finance_dashboard.frontend.presenters.imports import (
    PREVIEW_COLUMNS,
    PROBLEM_COLUMNS,
    PreviewResult,
    load_preview,
)
from finance_dashboard.frontend.table import RowTable


class ImportDialog(ActionDialog):
    def __init__(
        self, service: ImportService, accounts: Sequence[Account], parent: QWidget
    ) -> None:
        super().__init__("Kontoauszug importieren", "Importieren", parent)
        self._service = service
        self._path: Path | None = None
        self._result = PreviewResult()
        self._is_loading = False
        self._balance_to_retry: Balance | None = None
        self.resize(920, 680)

        self.path_edit = QLineEdit(readOnly=True, placeholderText="Keine Datei gewählt")
        self.path_button = Button("&Datei wählen", icon="search")
        self.format_box = ComboBox()
        self.format_box.setPlaceholderText("Wählen")
        for statement_format in service.formats:
            self.format_box.addItem(statement_format.name, statement_format)
        self.format_box.setCurrentIndex(-1)
        self.account_box = ComboBox()
        self.account_box.setPlaceholderText("Wählen")
        for account in accounts:
            self.account_box.addItem(account.name, account.id)
        self.account_box.setCurrentIndex(0 if len(accounts) == 1 else -1)
        self.inputs = self._create_inputs()

        self.message_area = MessageArea()
        self.preview_table = RowTable(PREVIEW_COLUMNS)
        self.problem_table = RowTable(PROBLEM_COLUMNS)
        self.amount_edit = QLineEdit(placeholderText="z. B. 1.234,56")
        self.date_edit = DateEdit()
        self.balance_inputs = self._create_balance_inputs()

        self.body.addWidget(self.inputs)
        self.body.addWidget(self.message_area)
        self.body.addWidget(self.preview_table, 1)
        self.body.addWidget(self.problem_table, 1)
        self.body.addWidget(self.balance_inputs)

        self.path_button.clicked.connect(self._choose_file)
        self.format_box.currentIndexChanged.connect(self._load)
        self.account_box.currentIndexChanged.connect(self._load)
        self.amount_edit.textChanged.connect(self._update_action_button)
        self.message_area.show_message(Level.INFO, "Wähle Datei, Format und Konto.")
        self._show(PreviewResult())

    def set_file(self, path: Path) -> None:
        self._path = path
        self.path_edit.setText(str(path))
        self._load()

    def accept(self) -> None:
        preview = self._result.preview
        if preview is None:
            return
        balance = self._entered_balance()
        commit = partial(self._service.commit, preview, balance)
        if try_action(self, commit):
            super().accept()
        else:
            # Shows which transactions were saved before the error.
            self._balance_to_retry = balance
            self._load()

    def reject(self) -> None:
        # The background task needs the dialog until the file is read.
        if not self._is_loading:
            super().reject()

    def _create_inputs(self) -> QWidget:
        file_row = QHBoxLayout()
        file_row.setSpacing(Space.S)
        file_row.addWidget(FormField("Datei", self.path_edit), 1)
        file_row.addWidget(self.path_button, alignment=Qt.AlignmentFlag.AlignBottom)
        choices = QHBoxLayout()
        choices.setSpacing(Space.M)
        choices.addWidget(FormField("&Format", self.format_box), 1)
        choices.addWidget(FormField("&Konto", self.account_box), 1)

        inputs = QWidget()
        layout = QVBoxLayout(inputs)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(Space.M)
        layout.addLayout(file_row)
        layout.addLayout(choices)
        return inputs

    def _create_balance_inputs(self) -> QWidget:
        fields = QHBoxLayout()
        fields.setSpacing(Space.M)
        fields.addWidget(FormField("Konto&stand in €", self.amount_edit), 1)
        fields.addWidget(FormField("Am &Ende des Tages", self.date_edit), 1)

        inputs = QWidget()
        layout = QVBoxLayout(inputs)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(Space.S)
        layout.addWidget(
            label("Die Datei enthält keinen Kontostand. Gib ihn ein:", "strong")
        )
        layout.addLayout(fields)
        return inputs

    def _choose_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Datei wählen", "", "CSV-Dateien (*.csv);;Alle Dateien (*)"
        )
        if path:
            self.set_file(Path(path))

    def _load(self) -> None:
        statement_format = self.format_box.currentData()
        account_id = self.account_box.currentData()
        if self._path is None or statement_format is None or account_id is None:
            return
        self._set_loading(True)
        self.message_area.show_message(Level.INFO, "Die Datei wird gelesen …")
        load = partial(
            load_preview, self._service, self._path, statement_format, account_id
        )
        task = BackgroundTask(load, self)
        task.succeeded.connect(self._finish_loading)
        task.failed.connect(self._fail_loading)
        task.start()

    def _finish_loading(self, result: PreviewResult) -> None:
        self._set_loading(False)
        if result.preview is None:
            self.message_area.show_message(
                Level.ERROR,
                result.summary,
                "Es wurde nichts geändert. Prüfe, ob Format und Konto stimmen.",
            )
        else:
            self.message_area.show_message(Level.INFO, result.summary)
        self._show(result)
        if self._balance_to_retry is not None:
            self._suggest_balance(self._balance_to_retry)
            self._balance_to_retry = None

    def _fail_loading(self, error: Exception) -> None:
        """Report a programming error instead of waiting forever."""
        self._set_loading(False)
        self.message_area.show_message(
            Level.ERROR,
            "Beim Lesen ist ein unerwarteter Fehler aufgetreten.",
            "Es wurde nichts geändert. Versuche es mit einer anderen Datei.",
        )
        self._show(PreviewResult())
        raise error

    def _set_loading(self, is_loading: bool) -> None:
        self._is_loading = is_loading
        self.inputs.setEnabled(not is_loading)
        self.cancel_button.setEnabled(not is_loading)
        self._update_action_button()

    def _show(self, result: PreviewResult) -> None:
        self._result = result
        preview = result.preview
        self.preview_table.set_rows(preview.rows if preview else ())
        self.preview_table.setVisible(not result.problems)
        self.problem_table.set_rows(result.problems)
        self.problem_table.setVisible(bool(result.problems))
        self.balance_inputs.setVisible(preview is not None and preview.needs_balance)
        self._suggest_balance(preview.suggested_balance if preview else None)
        self._update_action_button()

    def _suggest_balance(self, balance: Balance | None) -> None:
        today = QDate.currentDate()
        day = today if balance is None else QDate(balance.date)
        # A date far in the future would keep all later balances from being used.
        self.date_edit.setMaximumDate(max(today, day))
        self.date_edit.setDate(day)
        self.amount_edit.setText(
            "" if balance is None else format_amount(balance.amount)
        )

    def _entered_balance(self) -> Balance | None:
        amount = parse_amount(self.amount_edit.text())
        if amount is None:
            return None
        return Balance(amount, self.date_edit.date().toPython())

    def _update_action_button(self) -> None:
        preview = self._result.preview
        self.action_button.setEnabled(
            not self._is_loading
            and preview is not None
            and (not preview.needs_balance or self._entered_balance() is not None)
        )
