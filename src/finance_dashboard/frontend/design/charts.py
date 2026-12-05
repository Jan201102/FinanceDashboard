"""Charts. The only module that uses Qt Charts."""

from dataclasses import dataclass
from decimal import Decimal

from PySide6.QtCharts import QChart, QChartView, QPieSeries, QPieSlice
from PySide6.QtCore import QMargins, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QResizeEvent
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QVBoxLayout, QWidget

from finance_dashboard.frontend.design.controls import Button, Variant
from finance_dashboard.frontend.design.display import label
from finance_dashboard.frontend.design.formatting import (
    NO_BREAK_SPACE,
    format_amount,
)
from finance_dashboard.frontend.design.tables import (
    category_color,
    category_dot,
)
from finance_dashboard.frontend.design.theme import on_theme, theme
from finance_dashboard.frontend.design.tokens import Size, Space


@dataclass(frozen=True)
class CategoryShare:
    """Positive spending of one category. `slot` is its color, None is unassigned."""

    name: str
    amount: Decimal
    slot: int | None


class CategoryChart(QWidget):
    """A ring chart of spending per category with a legend of all values."""

    category_clicked = Signal(int)
    """Contains the position of the share, because names need not be unique."""

    def __init__(self, shares: list[CategoryShare]) -> None:
        super().__init__()
        self._shares = shares
        self._total = sum((share.amount for share in shares), Decimal(0))
        self._series = QPieSeries()
        self._series.setHoleSize(0.64)
        self._series.setPieSize(0.96)
        for position, share in enumerate(shares):
            self._add_slice(position, share)

        chart = QChart()
        chart.addSeries(self._series)
        chart.legend().hide()
        chart.setBackgroundVisible(False)
        chart.setMargins(QMargins(0, 0, 0, 0))
        chart.layout().setContentsMargins(0, 0, 0, 0)
        self._view = _RingView(chart)
        self._show_center("Ausgaben", self._total)

        self._legend_buttons: list[Button] = []
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(Space.XL)
        layout.addWidget(self._view, 1)
        layout.addLayout(self._create_legend(), 1)
        on_theme(self, self._update_colors)

    def _add_slice(self, position: int, share: CategoryShare) -> None:
        pie_slice = QPieSlice(share.name, float(share.amount))
        pie_slice.hovered.connect(
            lambda inside: (
                self._show_center(share.name, share.amount)
                if inside
                else self._show_center("Ausgaben", self._total)
            )
        )
        pie_slice.clicked.connect(lambda: self.category_clicked.emit(position))
        self._series.append(pie_slice)

    def _create_legend(self) -> QVBoxLayout:
        grid = QGridLayout()
        grid.setHorizontalSpacing(Space.L)
        grid.setVerticalSpacing(0)
        grid.setColumnStretch(0, 1)
        right = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        for row, share in enumerate(self._shares):
            # Otherwise, Qt uses & as the mark of a keyboard shortcut.
            button = Button(share.name.replace("&", "&&"), Variant.GHOST)
            button.setProperty("legend", True)
            button.setIconSize(QSize(Size.DOT, Size.DOT))
            button.clicked.connect(
                lambda _=False, position=row: self.category_clicked.emit(position)
            )
            self._legend_buttons.append(button)
            percent = f"{share.amount / self._total:.0%}".replace(
                "%", f"{NO_BREAK_SPACE}%"
            )
            grid.addWidget(button, row, 0)
            grid.addWidget(label(format_amount(share.amount)), row, 1, right)
            grid.addWidget(label(percent, "muted"), row, 2, right)
        legend = QVBoxLayout()
        legend.addStretch()
        legend.addLayout(grid)
        legend.addStretch()
        return legend

    def _show_center(self, name: str, amount: Decimal) -> None:
        self._view.set_center(name, format_amount(amount))

    def _update_colors(self) -> None:
        gap = QPen(QColor(theme.colors.surface), 2)
        for share, pie_slice, button in zip(
            self._shares, self._series.slices(), self._legend_buttons, strict=True
        ):
            pie_slice.setBrush(QColor(category_color(share.slot)))
            pie_slice.setPen(gap)
            button.setIcon(category_dot(share.slot))


class _RingView(QChartView):
    """A chart view with a name and a value in the middle of the ring."""

    def __init__(self, chart: QChart) -> None:
        super().__init__(chart)
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setMinimumSize(220, 220)
        self.setStyleSheet("background: transparent; border: none;")
        self._center = QWidget(self)
        self._center.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._name = label("", "caption")
        self._value = label("", "heading")
        layout = QVBoxLayout(self._center)
        layout.setSpacing(0)
        for text in (self._name, self._value):
            text.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(text)

    def set_center(self, name: str, value: str) -> None:
        self._name.setText(name)
        self._value.setText(value)
        self._place_center()

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._place_center()

    def _place_center(self) -> None:
        self._center.adjustSize()
        self._center.move(self.rect().center() - self._center.rect().center())
