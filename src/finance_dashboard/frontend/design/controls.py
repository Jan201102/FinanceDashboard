"""Controls for user input that plain Qt widgets do not cover.

All other Qt widgets are styled by the style sheet and can be used directly.
"""

from enum import StrEnum

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPaintEvent, QPen, QTextCharFormat
from PySide6.QtWidgets import (
    QAbstractButton,
    QButtonGroup,
    QComboBox,
    QDateEdit,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListView,
    QMenu,
    QPushButton,
    QSizePolicy,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from finance_dashboard.frontend.design.display import label, set_style_property
from finance_dashboard.frontend.design.theme import on_theme, set_icon, theme
from finance_dashboard.frontend.design.tokens import Size, Space


class Variant(StrEnum):
    PRIMARY = "primary"  # the main action, at most one per view or dialog
    SECONDARY = "secondary"
    GHOST = "ghost"  # minor actions inside cards and tables
    DANGER = "danger"  # confirms a deletion


_ICON_COLORS = {
    Variant.PRIMARY: "on_accent",
    Variant.SECONDARY: "text",
    Variant.GHOST: "accent",
    Variant.DANGER: "on_danger",
}


class Button(QPushButton):
    def __init__(
        self,
        text: str,
        variant: Variant = Variant.SECONDARY,
        icon: str | None = None,
    ) -> None:
        super().__init__(text)
        self.setProperty("variant", variant.value)
        self.setAutoDefault(False)
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        if icon:
            self.setIconSize(QSize(Size.ICON, Size.ICON))
            set_icon(self, icon, _ICON_COLORS[variant])

    def setMenu(self, menu: QMenu) -> None:
        self.setProperty("hasMenu", True)
        super().setMenu(menu)


class IconButton(QToolButton):
    """A button without text. The description is its tooltip and accessible name."""

    def __init__(self, icon: str, description: str) -> None:
        super().__init__()
        self.setIconSize(QSize(Size.ICON, Size.ICON))
        self.setToolTip(description)
        self.setAccessibleName(description)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        set_icon(self, icon)


class SegmentedControl(QFrame):
    """Chooses one of two to four options that are always visible."""

    changed = Signal(int)

    def __init__(self, options: list[str], selected: int = 0) -> None:
        super().__init__()
        self.setProperty("role", "segments")
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.setSpacing(2)
        self._group = QButtonGroup(self)
        for index, option in enumerate(options):
            button = QPushButton(option)
            button.setCheckable(True)
            button.setAutoDefault(False)
            button.setChecked(index == selected)
            self._group.addButton(button, index)
            layout.addWidget(button)
        self._group.idClicked.connect(self.changed)

    def selected(self) -> int:
        return self._group.checkedId()


class Switch(QAbstractButton):
    """Turns a setting on or off immediately, without a button to apply it."""

    TRACK = QSize(36, 20)

    def __init__(self, text: str, checked: bool = False) -> None:
        super().__init__()
        self.setText(text)
        self.setCheckable(True)
        self.setChecked(checked)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)

    def sizeHint(self) -> QSize:
        text_width = self.fontMetrics().horizontalAdvance(self.text())
        return QSize(self.TRACK.width() + Space.S + text_width + 4, 28)

    def paintEvent(self, event: QPaintEvent) -> None:
        colors = theme.colors
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        top = (self.height() - self.TRACK.height()) / 2
        track = QRectF(1, top, self.TRACK.width(), self.TRACK.height())
        radius = track.height() / 2

        if not self.isEnabled():
            edge, fill, knob = colors.border, colors.surface_sunken, colors.border
        elif self.isChecked():
            edge, fill, knob = colors.accent, colors.accent, colors.on_accent
        else:
            edge, fill = colors.border_strong, colors.surface
            knob = colors.border_strong
        if self.hasFocus():
            edge = colors.text if self.isChecked() else colors.accent
        painter.setPen(QPen(QColor(edge), 2 if self.hasFocus() else 1))
        painter.setBrush(QColor(fill))
        painter.drawRoundedRect(track.adjusted(0.5, 0.5, -0.5, -0.5), radius, radius)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(knob))
        left = track.right() - 16 if self.isChecked() else track.left() + 4
        painter.drawEllipse(QRectF(left, track.top() + 4, 12, 12))

        painter.setPen(
            QColor(colors.text if self.isEnabled() else colors.text_disabled)
        )
        text_area = self.rect().adjusted(self.TRACK.width() + Space.S + 1, 0, 0, 0)
        painter.drawText(text_area, Qt.AlignmentFlag.AlignVCenter, self.text())


class ComboBox(QComboBox):
    """A combo box whose popup has rounded corners."""

    def __init__(self, options: list[str] | None = None) -> None:
        super().__init__()
        self.setView(QListView())
        _round_corners(self.view().window())
        self.addItems(options or [])


class Menu(QMenu):
    """A menu with rounded corners."""

    def __init__(self, title: str = "", parent: QWidget | None = None) -> None:
        super().__init__(title, parent)
        _round_corners(self)


def _round_corners(popup: QWidget) -> None:
    """Make the window transparent, so that its style sheet defines its shape."""
    popup.setWindowFlags(
        popup.windowFlags()
        | Qt.WindowType.FramelessWindowHint
        | Qt.WindowType.NoDropShadowWindowHint
    )
    popup.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)


class DateEdit(QDateEdit):
    """A date input with a calendar in the colors of the theme."""

    def __init__(self) -> None:
        super().__init__()
        self.setCalendarPopup(True)
        self.setDisplayFormat("dd.MM.yyyy")
        calendar = self.calendarWidget()
        calendar.setVerticalHeaderFormat(calendar.VerticalHeaderFormat.NoVerticalHeader)
        on_theme(self, self._color_calendar)

    def _color_calendar(self) -> None:
        calendar = self.calendarWidget()
        header = QTextCharFormat()
        header.setForeground(QColor(theme.colors.text_muted))
        header.setBackground(QColor(theme.colors.surface))
        calendar.setHeaderTextFormat(header)
        weekend = QTextCharFormat()  # Qt shows weekends in red, which means danger
        weekend.setForeground(QColor(theme.colors.text))
        for day in (Qt.DayOfWeek.Saturday, Qt.DayOfWeek.Sunday):
            calendar.setWeekdayTextFormat(day, weekend)


class FormField(QWidget):
    """An input with its label above and a hint or an error message below."""

    def __init__(self, text: str, field: QWidget, hint: str = "") -> None:
        super().__init__()
        self.field = field
        self._hint = hint
        caption = QLabel(text)
        caption.setBuddy(field)
        field.setAccessibleName(text.replace("&", ""))
        self._message = label(hint, "caption")
        self._message.setWordWrap(True)
        self._message.setVisible(bool(hint))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(Space.XS)
        layout.addWidget(caption)
        layout.addWidget(field)
        layout.addWidget(self._message)

    def set_error(self, message: str) -> None:
        """Show what is wrong and how to fix it. An empty message clears the error."""
        set_style_property(self.field, "invalid", bool(message))
        set_style_property(self._message, "role", "error" if message else "caption")
        self._message.setText(message or self._hint)
        self._message.setVisible(bool(message or self._hint))
