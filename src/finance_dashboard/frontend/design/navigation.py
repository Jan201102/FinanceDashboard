"""Components to move between views and periods."""

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QListWidget, QListWidgetItem, QWidget

from finance_dashboard.frontend.design.controls import IconButton
from finance_dashboard.frontend.design.display import label
from finance_dashboard.frontend.design.theme import on_theme, theme
from finance_dashboard.frontend.design.tokens import Size


class Sidebar(QListWidget):
    """The main navigation. Use `currentRowChanged` to switch the view."""

    def __init__(self, entries: list[tuple[str, str]]) -> None:
        """Create the entries from pairs of icon name and text."""
        super().__init__()
        self.setProperty("role", "sidebar")
        self.setAccessibleName("Navigation")
        self.setFixedWidth(Size.SIDEBAR)
        self.setIconSize(QSize(Size.ICON, Size.ICON))
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._icons = [icon for icon, _ in entries]
        for _, text in entries:
            self.addItem(QListWidgetItem(text))
        on_theme(self, self._update_icons)
        self.setCurrentRow(0)

    def _update_icons(self) -> None:
        colors = theme.colors
        for row, name in enumerate(self._icons):
            icon = theme.icon(name, colors.text_muted, colors.on_accent)
            self.item(row).setIcon(icon)


class PeriodSwitcher(QWidget):
    """Shows the selected month or year and moves to the previous or next one."""

    moved = Signal(int)  # -1 or 1

    def __init__(self, text: str) -> None:
        super().__init__()
        back = IconButton("chevron-left", "Vorheriger Zeitraum")
        forward = IconButton("chevron-right", "Nächster Zeitraum")
        back.clicked.connect(lambda: self.moved.emit(-1))
        forward.clicked.connect(lambda: self.moved.emit(1))
        self._text = label(text, "heading")
        self._text.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._text.setMinimumWidth(140)  # keeps the buttons in place
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        for widget in (back, self._text, forward):
            layout.addWidget(widget)

    def set_text(self, text: str) -> None:
        self._text.setText(text)
