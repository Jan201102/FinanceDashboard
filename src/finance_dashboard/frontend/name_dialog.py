"""Dialog to enter a name."""

from collections.abc import Callable

from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLineEdit,
    QWidget,
)

from finance_dashboard.frontend.dialogs import try_action


class NameDialog(QDialog):
    """Stays open until save(name) accepts the input."""

    def __init__(
        self, title: str, name: str, save: Callable[[str], object], parent: QWidget
    ) -> None:
        super().__init__(parent)
        self._save = save
        self.setWindowTitle(title)
        self.setMinimumWidth(360)

        self.name_edit = QLineEdit(name)
        self.name_edit.selectAll()
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QFormLayout(self)
        layout.addRow("&Name:", self.name_edit)
        layout.addRow(buttons)

    def accept(self) -> None:
        if try_action(self, lambda: self._save(self.name_edit.text())):
            super().accept()
