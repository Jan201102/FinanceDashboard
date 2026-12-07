"""Dialog to enter a name."""

from collections.abc import Callable

from PySide6.QtWidgets import QLineEdit, QWidget

from finance_dashboard.backend.application.errors import InvalidInputError
from finance_dashboard.frontend.design.controls import FormField
from finance_dashboard.frontend.dialogs import FormDialog


class NameDialog(FormDialog):
    """Calls save(name), which can reject the name."""

    def __init__(
        self,
        title: str,
        action: str,
        name: str,
        save: Callable[[str], object],
        parent: QWidget,
    ) -> None:
        super().__init__(title, action, parent)
        self._save = save
        self.setMinimumWidth(400)
        self.name_edit = QLineEdit(name)
        self.name_edit.selectAll()
        self.name_field = FormField("&Name", self.name_edit)
        self.body.addWidget(self.name_field)

    def submit(self) -> None:
        self._save(self.name_edit.text())

    def clear_errors(self) -> None:
        self.name_field.set_error("")

    def show_error(self, error: InvalidInputError) -> None:
        self.name_field.set_error(str(error))
