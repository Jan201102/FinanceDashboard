"""Dialog to create or change an account."""

from collections.abc import Callable

from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QWidget,
)

from finance_dashboard.backend.domain.accounts import Account
from finance_dashboard.frontend.dialogs import try_action


class AccountDialog(QDialog):
    """Stays open until save(name, iban) accepts the input."""

    def __init__(
        self,
        save: Callable[[str, str], object],
        account: Account | None,
        parent: QWidget,
    ) -> None:
        super().__init__(parent)
        self._save = save
        self.setWindowTitle("Konto bearbeiten" if account else "Neues Konto")
        self.setMinimumWidth(420)

        self.name_edit = QLineEdit(account.name if account else "")
        self.iban_edit = QLineEdit(account.iban if account else "")
        hint = QLabel(
            "Optional. Mit der IBAN werden Umbuchungen zwischen eigenen Konten erkannt."
        )
        hint.setWordWrap(True)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QFormLayout(self)
        layout.addRow("&Name:", self.name_edit)
        layout.addRow("&IBAN:", self.iban_edit)
        layout.addRow("", hint)
        layout.addRow(buttons)

    def accept(self) -> None:
        name, iban = self.name_edit.text(), self.iban_edit.text()
        if try_action(self, lambda: self._save(name, iban)):
            super().accept()
