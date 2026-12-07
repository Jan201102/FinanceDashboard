"""Helpers to open dialogs and show messages."""

from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QDialogButtonBox,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from finance_dashboard.backend.application.errors import InvalidInputError
from finance_dashboard.backend.application.ports import StorageError
from finance_dashboard.frontend.design.controls import Variant
from finance_dashboard.frontend.design.dialogs import DeleteDialog
from finance_dashboard.frontend.design.display import set_style_property
from finance_dashboard.frontend.design.tokens import Space


class ActionDialog(QDialog):
    """A dialog with a main action and a button to cancel. Add content to the body."""

    def __init__(self, title: str, action: str, parent: QWidget) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        buttons = QDialogButtonBox()
        self.cancel_button: QPushButton = buttons.addButton(
            "Abbrechen", QDialogButtonBox.ButtonRole.RejectRole
        )
        self.action_button: QPushButton = buttons.addButton(
            action, QDialogButtonBox.ButtonRole.AcceptRole
        )
        self.action_button.setDefault(True)
        set_style_property(self.action_button, "variant", Variant.PRIMARY.value)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        self.body = QVBoxLayout()
        self.body.setSpacing(Space.L)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(Space.XL, Space.XL, Space.XL, Space.XL)
        layout.setSpacing(Space.L)
        layout.addLayout(self.body)
        layout.addWidget(buttons)


class FormDialog(ActionDialog):
    """Stays open until the input is accepted. Errors are shown at the input."""

    def accept(self) -> None:
        self.clear_errors()
        try:
            self.submit()
        except InvalidInputError as error:
            self.show_error(error)
        except StorageError as error:
            show_problem(self, str(error))
        else:
            super().accept()

    def submit(self) -> None:
        """Save the input or raise InvalidInputError or StorageError."""
        raise NotImplementedError

    def clear_errors(self) -> None:
        raise NotImplementedError

    def show_error(self, error: InvalidInputError) -> None:
        raise NotImplementedError


def run_dialog(dialog: QDialog) -> bool:
    """Open a dialog, delete it when it is closed and return whether it was accepted."""
    is_accepted = bool(dialog.exec())
    dialog.deleteLater()
    return is_accepted


def try_action(parent: QWidget, action: Callable[[], object]) -> bool:
    """Run an action and return whether it succeeded. Otherwise show the reason."""
    QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
    try:
        action()
    except (InvalidInputError, StorageError) as error:
        message = str(error)
    else:
        return True
    finally:
        QApplication.restoreOverrideCursor()
    show_problem(parent, message)
    return False


def show_problem(parent: QWidget, message: str) -> None:
    QMessageBox.warning(
        parent, "Nicht möglich", message, QMessageBox.StandardButton.Close
    )


def confirm_delete(parent: QWidget, question: str, consequence: str) -> bool:
    dialog = DeleteDialog(parent, question, consequence)
    is_confirmed = dialog.confirmed()
    dialog.deleteLater()
    return is_confirmed
