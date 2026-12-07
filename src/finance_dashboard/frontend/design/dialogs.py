"""Dialogs that ask the user to confirm something."""

from PySide6.QtWidgets import QMessageBox, QWidget

from finance_dashboard.frontend.design.controls import Variant
from finance_dashboard.frontend.design.display import set_style_property


class DeleteDialog(QMessageBox):
    """Asks before deleting. Enter and Escape cancel, so nothing is lost by accident."""

    def __init__(self, parent: QWidget, question: str, consequence: str) -> None:
        super().__init__(parent)
        self.setWindowTitle("Löschen")
        self.setText(question)
        self.setInformativeText(consequence)
        self.delete_button = self.addButton(
            "Löschen", QMessageBox.ButtonRole.DestructiveRole
        )
        set_style_property(self.delete_button, "variant", Variant.DANGER.value)
        self.cancel_button = self.addButton(
            "Abbrechen", QMessageBox.ButtonRole.RejectRole
        )
        self.setDefaultButton(self.cancel_button)
        self.setEscapeButton(self.cancel_button)

    def confirmed(self) -> bool:
        """Show the dialog and return whether the user chose to delete."""
        self.exec()
        return self.clickedButton() is self.delete_button
