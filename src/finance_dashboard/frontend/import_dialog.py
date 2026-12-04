"""Dialog to import a bank export with a preview (IMP-2)."""

from collections.abc import Sequence
from functools import partial
from pathlib import Path

from PySide6.QtCore import QDate
from PySide6.QtWidgets import (
    QComboBox,
    QDateEdit,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from finance_dashboard.backend.application.import_service import ImportService
from finance_dashboard.backend.domain.accounts import Account
from finance_dashboard.backend.domain.statements import Balance
from finance_dashboard.frontend.background import BackgroundTask
from finance_dashboard.frontend.dialogs import try_action
from finance_dashboard.frontend.presenters.formatting import (
    format_amount,
    parse_amount,
)
from finance_dashboard.frontend.presenters.imports import (
    PREVIEW_COLUMNS,
    PROBLEM_COLUMNS,
    PreviewResult,
    load_preview,
)
from finance_dashboard.frontend.table import RowTable


class ImportDialog(QDialog):
    def __init__(
        self, service: ImportService, accounts: Sequence[Account], parent: QWidget
    ) -> None:
        super().__init__(parent)
        self._service = service
        self._path: Path | None = None
        self._result = PreviewResult()
        self._is_loading = False
        self._balance_to_retry: Balance | None = None
        self.setWindowTitle("Kontoauszug importieren")
        self.resize(900, 600)

        self.path_edit = QLineEdit(readOnly=True, placeholderText="Keine Datei gewählt")
        self.path_button = QPushButton("&Datei wählen …")
        self.format_box = QComboBox(placeholderText="Bitte wählen")
        for statement_format in service.formats:
            self.format_box.addItem(statement_format.name, statement_format)
        self.format_box.setCurrentIndex(-1)
        self.account_box = QComboBox(placeholderText="Bitte wählen")
        for account in accounts:
            self.account_box.addItem(account.name, account.id)
        self.account_box.setCurrentIndex(0 if len(accounts) == 1 else -1)
        self.inputs = self._create_inputs()

        self.summary_label = QLabel("Wählen Sie Datei, Format und Konto.")
        self.preview_table = RowTable(PREVIEW_COLUMNS)
        self.problem_table = RowTable(PROBLEM_COLUMNS)
        self.amount_edit = QLineEdit(placeholderText="z. B. 1.234,56")
        self.date_edit = QDateEdit(QDate.currentDate(), calendarPopup=True)
        self.date_edit.setDisplayFormat("dd.MM.yyyy")
        self.balance_group = self._create_balance_group()
        buttons = QDialogButtonBox()
        self.cancel_button = buttons.addButton(QDialogButtonBox.StandardButton.Cancel)
        self.import_button = buttons.addButton(
            "&Importieren", QDialogButtonBox.ButtonRole.AcceptRole
        )

        layout = QVBoxLayout(self)
        layout.addWidget(self.inputs)
        layout.addWidget(self.summary_label)
        layout.addWidget(self.preview_table)
        layout.addWidget(self.problem_table)
        layout.addWidget(self.balance_group)
        layout.addWidget(buttons)

        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        self.path_button.clicked.connect(self._choose_file)
        self.format_box.currentIndexChanged.connect(self._load)
        self.account_box.currentIndexChanged.connect(self._load)
        self.amount_edit.textChanged.connect(self._update_import_button)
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
        inputs = QWidget()
        file_row = QHBoxLayout()
        file_row.addWidget(self.path_edit)
        file_row.addWidget(self.path_button)
        layout = QFormLayout(inputs)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addRow("Datei:", file_row)
        layout.addRow("&Format:", self.format_box)
        layout.addRow("&Konto:", self.account_box)
        return inputs

    def _create_balance_group(self) -> QGroupBox:
        group = QGroupBox("Die Datei enthält keinen Kontostand. Bitte eingeben:")
        layout = QFormLayout(group)
        layout.addRow("Konto&stand in €:", self.amount_edit)
        layout.addRow("am &Ende des Tages:", self.date_edit)
        return group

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
        self.summary_label.setText("Die Datei wird gelesen …")
        load = partial(
            load_preview, self._service, self._path, statement_format, account_id
        )
        task = BackgroundTask(load, self)
        task.succeeded.connect(self._finish_loading)
        task.failed.connect(self._fail_loading)
        task.start()

    def _finish_loading(self, result: PreviewResult) -> None:
        self._set_loading(False)
        self.summary_label.setText(result.summary)
        self._show(result)
        if self._balance_to_retry is not None:
            self._suggest_balance(self._balance_to_retry)
            self._balance_to_retry = None

    def _fail_loading(self, error: Exception) -> None:
        """Report a programming error instead of waiting forever."""
        self._set_loading(False)
        self.summary_label.setText(
            "Beim Lesen ist ein unerwarteter Fehler aufgetreten."
        )
        self._show(PreviewResult())
        raise error

    def _set_loading(self, is_loading: bool) -> None:
        self._is_loading = is_loading
        self.inputs.setEnabled(not is_loading)
        self.cancel_button.setEnabled(not is_loading)
        self._update_import_button()

    def _show(self, result: PreviewResult) -> None:
        self._result = result
        preview = result.preview
        self.preview_table.set_rows(preview.rows if preview else ())
        self.preview_table.setVisible(not result.problems)
        self.problem_table.set_rows(result.problems)
        self.problem_table.setVisible(bool(result.problems))
        self.balance_group.setVisible(preview is not None and preview.needs_balance)
        self._suggest_balance(preview.suggested_balance if preview else None)
        self._update_import_button()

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

    def _update_import_button(self) -> None:
        preview = self._result.preview
        self.import_button.setEnabled(
            not self._is_loading
            and preview is not None
            and (not preview.needs_balance or self._entered_balance() is not None)
        )
