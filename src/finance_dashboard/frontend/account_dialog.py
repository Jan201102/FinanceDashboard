"""Dialog to create or change an account."""

from collections.abc import Callable

from PySide6.QtWidgets import QLineEdit, QWidget

from finance_dashboard.backend.application.errors import (
    InvalidIbanError,
    InvalidInputError,
)
from finance_dashboard.backend.domain.accounts import Account
from finance_dashboard.frontend.design.controls import FormField
from finance_dashboard.frontend.dialogs import FormDialog


class AccountDialog(FormDialog):
    """Calls save(name, iban), which can reject the input."""

    def __init__(
        self,
        save: Callable[[str, str], object],
        account: Account | None,
        parent: QWidget,
    ) -> None:
        super().__init__(
            "Konto bearbeiten" if account else "Konto anlegen",
            "Speichern" if account else "Anlegen",
            parent,
        )
        self._save = save
        self.setMinimumWidth(440)
        self.name_edit = QLineEdit(account.name if account else "")
        self.name_field = FormField("&Name", self.name_edit)
        self.iban_edit = QLineEdit(account.iban if account else "")
        self.iban_field = FormField(
            "&IBAN (optional)",
            self.iban_edit,
            "Damit werden Umbuchungen zwischen eigenen Konten erkannt.",
        )
        self.body.addWidget(self.name_field)
        self.body.addWidget(self.iban_field)

    def submit(self) -> None:
        self._save(self.name_edit.text(), self.iban_edit.text())

    def clear_errors(self) -> None:
        self.name_field.set_error("")
        self.iban_field.set_error("")

    def show_error(self, error: InvalidInputError) -> None:
        is_iban = isinstance(error, InvalidIbanError)
        field = self.iban_field if is_iban else self.name_field
        field.set_error(str(error))
