"""Components that show information: text, cards, messages and budget levels."""

from decimal import Decimal
from enum import StrEnum

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import (
    QColor,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPen,
    QPolygonF,
)
from PySide6.QtWidgets import (
    QBoxLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from finance_dashboard.frontend.design.formatting import format_amount
from finance_dashboard.frontend.design.theme import theme
from finance_dashboard.frontend.design.tokens import Radius, Space


def set_style_property(widget: QWidget, name: str, value: object) -> None:
    """Change a property used in the style sheet and update the appearance."""
    widget.setProperty(name, value)
    widget.style().unpolish(widget)
    widget.style().polish(widget)


def label(text: str, role: str = "", *, wrap: bool = False) -> QLabel:
    """Return a text with a role: display, title, heading, strong, muted or caption."""
    result = QLabel(text)
    result.setProperty("role", role)
    result.setWordWrap(wrap)
    return result


def amount_label(amount: Decimal, role: str = "", *, income: bool = False) -> QLabel:
    """Return an amount. With `income`, a positive amount has a plus and is green."""
    result = label(format_amount(amount, show_plus=income), role)
    if income and amount > 0:
        result.setProperty("tone", "positive")
    return result


class IconLabel(QWidget):
    """A decorative icon that follows the theme."""

    def __init__(self, icon: str, color_name: str, size: int = 20) -> None:
        super().__init__()
        self._icon = icon
        self._color_name = color_name
        self.setFixedSize(size, size)

    def paintEvent(self, event: QPaintEvent) -> None:
        color = getattr(theme.colors, self._color_name)
        theme.icon(self._icon, color).paint(QPainter(self), self.rect())


class Card(QFrame):
    """Groups content that belongs together. Never put a card inside a card."""

    def __init__(self, title: str = "") -> None:
        super().__init__()
        self.setProperty("role", "card")
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(Space.L, Space.L, Space.L, Space.L)
        self.body.setSpacing(Space.M)
        if title:
            self.body.addWidget(label(title, "heading"))

    def add(self, item: QWidget | QBoxLayout) -> None:
        if isinstance(item, QWidget):
            self.body.addWidget(item)
        else:
            self.body.addLayout(item)


class Divider(QFrame):
    def __init__(self) -> None:
        super().__init__()
        self.setProperty("role", "divider")
        self.setFixedHeight(1)


class Level(StrEnum):
    INFO = "info"
    SUCCESS = "success"
    WARNING = "warning"
    ERROR = "error"


_LEVEL_COLORS = {
    Level.INFO: "accent",
    Level.SUCCESS: "positive",
    Level.WARNING: "warning",
    Level.ERROR: "danger",
}


class Badge(QLabel):
    """A short status, e.g. "Neu". Without a level it is neutral."""

    def __init__(self, text: str, level: Level | None = None) -> None:
        super().__init__(text)
        self.setProperty("role", "badge")
        self.setProperty("level", level.value if level else "")
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)


class Banner(QFrame):
    """A message inside a view. Say what happened and what the user can do."""

    def __init__(
        self, level: Level, title: str, text: str = "", action: QWidget | None = None
    ) -> None:
        super().__init__()
        self.setProperty("role", "banner")
        self.setProperty("level", level.value)
        texts = QVBoxLayout()
        texts.setSpacing(2)
        texts.addWidget(label(title, "strong", wrap=True))
        if text:
            texts.addWidget(label(text, wrap=True))
        layout = QHBoxLayout(self)
        layout.setContentsMargins(Space.M, Space.M, Space.M, Space.M)
        layout.setSpacing(Space.M)
        icon = IconLabel(level.value, _LEVEL_COLORS[level])
        layout.addWidget(icon, alignment=Qt.AlignmentFlag.AlignTop)
        layout.addLayout(texts, 1)
        if action:
            layout.addWidget(action)


class StatTile(Card):
    """One key figure with its name and an optional comparison."""

    def __init__(self, name: str, value: QLabel, note: str = "") -> None:
        super().__init__()
        self.body.setSpacing(Space.XS)
        self.add(label(name, "muted"))
        self.add(value)
        if note:
            self.add(label(note, "caption", wrap=True))
        self.body.addStretch()


class EmptyState(QWidget):
    """Shown instead of an empty list. Says how to fill it."""

    def __init__(
        self, icon: str, title: str, text: str, action: QWidget | None = None
    ) -> None:
        super().__init__()
        center = Qt.AlignmentFlag.AlignHCenter
        layout = QVBoxLayout(self)
        layout.setContentsMargins(Space.XL, Space.XL, Space.XL, Space.XL)
        layout.setSpacing(Space.S)
        layout.addStretch()
        layout.addWidget(IconLabel(icon, "accent", 36), alignment=center)
        layout.addWidget(label(title, "heading"), alignment=center)
        layout.addWidget(label(text, "muted"), alignment=center)
        if action:
            layout.addSpacing(Space.S)
            layout.addWidget(action, alignment=center)
        layout.addStretch()


class Meter(QWidget):
    """A bar that shows how much of a budget is spent. Overspending turns it red."""

    HEIGHT = 8

    def __init__(self, spent: Decimal, budget: Decimal) -> None:
        super().__init__()
        self._overspent = spent > budget
        # Refunds can make the spending negative.
        share = spent / budget if budget > 0 else Decimal(self._overspent)
        self._share = float(min(max(share, Decimal(0)), Decimal(1)))
        self.setFixedHeight(self.HEIGHT)

    def sizeHint(self) -> QSize:
        return QSize(120, self.HEIGHT)

    def paintEvent(self, event: QPaintEvent) -> None:
        colors = theme.colors
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        area = QRectF(self.rect())
        radius = area.height() / 2
        track = QPainterPath()
        track.addRoundedRect(area, radius, radius)
        painter.fillPath(track, QColor(colors.accent_soft))
        painter.setClipPath(track)
        painter.setBrush(QColor(colors.danger if self._overspent else colors.accent))
        area.setWidth(area.width() * self._share)
        painter.drawRoundedRect(area, radius, radius)


class EnvelopeCard(Card):
    """A budget envelope: what is left this month, below the flap of an envelope."""

    FLAP_HEIGHT = 34

    def __init__(self, name: str, spent: Decimal, budget: Decimal) -> None:
        super().__init__()
        remaining = budget - spent
        self._overspent = remaining < 0
        self.setMinimumWidth(180)
        self.body.setContentsMargins(
            Space.L, self.FLAP_HEIGHT + Space.M, Space.L, Space.L
        )
        self.body.setSpacing(Space.XS)
        self.add(label(name, "strong"))
        value = label(format_amount(abs(remaining)), "title")
        value.setProperty("tone", "danger" if self._overspent else "")
        self.add(value)
        self.add(label("überzogen" if self._overspent else "übrig", "caption"))
        self.body.addSpacing(Space.XS)
        self.add(Meter(spent, budget))
        summary = f"{format_amount(spent)} von {format_amount(budget)}"
        self.add(label(summary, "caption"))

    def paintEvent(self, event: QPaintEvent) -> None:
        super().paintEvent(event)
        colors = theme.colors
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        area = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        outline = QPainterPath()
        outline.addRoundedRect(area, Radius.CARD - 1, Radius.CARD - 1)
        painter.setClipPath(outline)
        flap = QPolygonF(
            [
                area.topLeft(),
                QPointF(area.center().x(), area.top() + self.FLAP_HEIGHT),
                area.topRight(),
            ]
        )
        fill = colors.danger_soft if self._overspent else colors.accent_soft
        painter.setPen(QPen(QColor(colors.border), 1))
        painter.setBrush(QColor(fill))
        painter.drawPolygon(flap)
