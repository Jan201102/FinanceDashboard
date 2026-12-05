"""Common layout of all views."""

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from finance_dashboard.frontend.design.display import label
from finance_dashboard.frontend.design.tokens import Space


class View(QWidget):
    """A page with a title and cards below. The main action is beside the title."""

    data_changed = Signal()

    def __init__(self, title: str) -> None:
        super().__init__()
        self._header = QHBoxLayout()
        self._header.addWidget(label(title, "title"))
        self._header.addStretch()
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(Space.S, Space.S, Space.L, Space.L)
        self.body.setSpacing(Space.L)
        self.body.addLayout(self._header)

    def set_main_action(self, button: QWidget) -> None:
        self._header.addWidget(button)

    def refresh(self) -> None:
        """Load and show the current data, or raise StorageError."""
        raise NotImplementedError


def row(*widgets: QWidget) -> QHBoxLayout:
    """Place controls side by side at their own width."""
    layout = QHBoxLayout()
    layout.setSpacing(Space.S)
    for widget in widgets:
        layout.addWidget(widget)
    layout.addStretch()
    return layout
