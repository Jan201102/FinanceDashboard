"""Layout helpers shared by the pages of the gallery."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QBoxLayout,
    QFrame,
    QHBoxLayout,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from finance_dashboard.frontend.design.display import Card, label
from finance_dashboard.frontend.design.tokens import Space


def _fill(layout: QBoxLayout, items: tuple[QWidget | QBoxLayout, ...]) -> None:
    for item in items:
        if isinstance(item, QWidget):
            layout.addWidget(item)
        else:
            layout.addLayout(item)


def row(*items: QWidget | QBoxLayout, spacing: int = Space.S) -> QHBoxLayout:
    """Place items side by side at their own width."""
    layout = QHBoxLayout()
    layout.setSpacing(spacing)
    _fill(layout, items)
    layout.addStretch()
    return layout


def columns(*items: QWidget | QBoxLayout) -> QHBoxLayout:
    """Place items side by side and share the width equally."""
    layout = QHBoxLayout()
    layout.setSpacing(Space.L)
    _fill(layout, items)
    for index in range(layout.count()):
        layout.setStretch(index, 1)
    return layout


def stack(*items: QWidget | QBoxLayout, spacing: int = Space.M) -> QVBoxLayout:
    """Place items below each other, starting at the top."""
    layout = QVBoxLayout()
    layout.setSpacing(spacing)
    _fill(layout, items)
    layout.addStretch()
    return layout


def card(title: str, *items: QWidget | QBoxLayout) -> Card:
    result = Card(title)
    for item in items:
        result.add(item)
    result.body.addStretch()
    return result


def page(
    title: str,
    *items: QWidget | QBoxLayout,
    actions: QWidget | None = None,
) -> QScrollArea:
    """Return a scrollable page with a title and optional controls beside it."""
    header = QHBoxLayout()
    header.addWidget(label(title, "title"))
    header.addStretch()
    if actions:
        header.addWidget(actions)

    content = QWidget()
    content.setProperty("role", "page")
    layout = QVBoxLayout(content)
    layout.setContentsMargins(Space.S, Space.S, Space.L, Space.XL)
    layout.setSpacing(Space.L)
    layout.addLayout(header)
    _fill(layout, items)
    layout.addStretch()

    area = QScrollArea()
    area.setWidget(content)
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.Shape.NoFrame)
    area.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    return area
