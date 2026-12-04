"""Helpers to open dialogs and show messages."""

from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QDialog, QMessageBox, QWidget

from finance_dashboard.backend.application.errors import InvalidInputError
from finance_dashboard.backend.application.ports import StorageError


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
    QMessageBox.warning(parent, "Nicht möglich", message)


def confirm(parent: QWidget, question: str) -> bool:
    """Ask before an action that cannot be undone. The default answer is no."""
    buttons = QMessageBox.StandardButton
    answer = QMessageBox.question(
        parent, "Bitte bestätigen", question, buttons.Yes | buttons.No, buttons.No
    )
    return answer == buttons.Yes
