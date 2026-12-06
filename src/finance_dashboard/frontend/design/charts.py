"""Charts. The only module that uses Qt Charts."""

from dataclasses import dataclass
from decimal import Decimal
from functools import partial

from PySide6.QtCharts import QChart, QChartView, QPieSeries, QPieSlice
from PySide6.QtCore import QMargins, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QResizeEvent
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QVBoxLayout, QWidget

from finance_dashboard.frontend.design.controls import Button, Switch, Variant
from finance_dashboard.frontend.design.display import label, set_style_property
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
class CategoryPart:
    """Spending of a subcategory, or with `is_main` of the category itself. It can be
    negative if refunds outweigh it."""

    name: str
    amount: Decimal
    is_main: bool = False


@dataclass(frozen=True)
class CategoryShare:
    """Positive spending of one category. `slot` is its color, None is unassigned."""

    name: str
    amount: Decimal
    slot: int | None
    parts: tuple[CategoryPart, ...] = ()


# Relative to the chart: (pie size, hole size).
_SINGLE_RING = (0.96, 0.64)
_INNER_RING = (0.76, 0.54)
_OUTER_RING = (0.96, 0.78)
# How far each further part of a category is mixed toward the card color.
_SHADE_STEP = 0.18
_MAX_SHADE = 0.6
# How far slices are mixed toward the card color while another one is hovered.
_FADE = 0.55

_Target = tuple[int, int | None]
"""A share's position, and the index of one of its parts or None for the share."""


@dataclass(frozen=True)
class _OuterSlice:
    """What a slice of the outer ring stands for."""

    target: _Target
    slot: int | None
    shade: float


class CategoryChart(QWidget):
    """A ring chart of spending per category with a legend of all values.

    An optional outer ring shows the parts of each category beside its slice.
    Hovering one of its parts highlights it and the row of its category.
    """

    category_clicked = Signal(int)
    """Contains the position of the share, because names need not be unique."""
    part_clicked = Signal(int, int)
    """Contains the position of the share and of the part in its parts."""
    parts_toggled = Signal(bool)

    def __init__(self, shares: list[CategoryShare], show_parts: bool = False) -> None:
        super().__init__()
        self._shares = shares
        self._total = sum((share.amount for share in shares), Decimal(0))
        self._highlighted: _Target | None = None
        self._series = QPieSeries()
        self._outer = QPieSeries()
        self._outer_slices: list[_OuterSlice] = []
        for position, share in enumerate(shares):
            self._add_slice(position, share)
            self._add_outer_slices(position, share)

        chart = QChart()
        chart.addSeries(self._series)
        chart.addSeries(self._outer)
        chart.legend().hide()
        chart.setBackgroundVisible(False)
        chart.setMargins(QMargins(0, 0, 0, 0))
        chart.layout().setContentsMargins(0, 0, 0, 0)
        self._view = _RingView(chart)
        self._show_center("Ausgaben", self._total)

        # Without any subcategory, the outer ring would only repeat the inner one, so
        # it is off, and so is its hidden switch. show_parts is the user's wish for
        # periods with subcategories.
        has_subcategories = any(
            not part.is_main for share in shares for part in share.parts
        )
        show_parts = show_parts and has_subcategories
        self.parts_switch = Switch("Unterkategorien", checked=show_parts)
        self.parts_switch.setVisible(has_subcategories)
        self.parts_switch.toggled.connect(self.set_parts_visible)
        self.parts_switch.toggled.connect(self.parts_toggled)

        self._main_buttons: list[Button] = []
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(Space.XL)
        layout.addWidget(self._view)
        # Limited, so the amounts stay close to their names in wide windows.
        legend = QWidget()
        legend.setLayout(self._create_legend())
        legend.setMaximumWidth(Size.RING * 3 // 2)
        layout.addWidget(legend, 1)
        layout.addStretch()
        self.set_parts_visible(show_parts)
        on_theme(self, self._update_colors)

    def parts_visible(self) -> bool:
        return self._outer.isVisible()

    def set_parts_visible(self, visible: bool) -> None:
        self._outer.setVisible(visible)
        pie, hole = _INNER_RING if visible else _SINGLE_RING
        # The pie first, because Qt enlarges it to a larger hole.
        self._series.setPieSize(pie)
        self._series.setHoleSize(hole)
        self._outer.setPieSize(_OUTER_RING[0])
        self._outer.setHoleSize(_OUTER_RING[1])
        self._highlight(None)

    def _add_slice(self, position: int, share: CategoryShare) -> None:
        pie_slice = QPieSlice(share.name, float(share.amount))
        pie_slice.hovered.connect(partial(self._hover, (position, None)))
        pie_slice.clicked.connect(lambda: self.category_clicked.emit(position))
        self._series.append(pie_slice)

    def _add_outer_slices(self, position: int, share: CategoryShare) -> None:
        """Fill exactly the angle of the share with its positive parts.

        Negative parts reduce the share but cannot be drawn, so the positive ones are
        scaled down to the share's amount. The labels keep the real amounts.
        """
        drawn = [(i, part) for i, part in enumerate(share.parts) if part.amount > 0]
        positive = sum((part.amount for _, part in drawn), Decimal(0))
        if not drawn:
            pie_slice = QPieSlice(share.name, float(share.amount))
            pie_slice.hovered.connect(partial(self._hover, (position, None)))
            pie_slice.clicked.connect(lambda: self.category_clicked.emit(position))
            self._outer.append(pie_slice)
            self._outer_slices.append(_OuterSlice((position, None), share.slot, 0))
            return
        for rank, (index, part) in enumerate(drawn):
            value = part.amount * share.amount / positive
            pie_slice = QPieSlice(self._name((position, index)), float(value))
            pie_slice.hovered.connect(partial(self._hover, (position, index)))
            pie_slice.clicked.connect(
                lambda index=index: self.part_clicked.emit(position, index)
            )
            self._outer.append(pie_slice)
            shade = min(rank * _SHADE_STEP, _MAX_SHADE)
            self._outer_slices.append(_OuterSlice((position, index), share.slot, shade))

    def _name(self, target: _Target) -> str:
        """Return the name for the ring. Several categories have spending of their
        own, so it carries the category's name there."""
        position, index = target
        share = self._shares[position]
        if index is None or share.parts[index].is_main:
            return share.name
        return share.parts[index].name

    def _amount(self, target: _Target) -> Decimal:
        position, index = target
        share = self._shares[position]
        return share.amount if index is None else share.parts[index].amount

    def _hover(self, target: _Target, inside: bool) -> None:
        """Name the hovered slice in the middle. Only a part is also highlighted,
        because the outer ring is hard to read otherwise."""
        if inside:
            self._show_center(self._name(target), self._amount(target))
        else:
            self._show_center("Ausgaben", self._total)
        if target[1] is not None:
            self._highlight(target if inside else None)

    def _highlight(self, target: _Target | None) -> None:
        """Bring out a part with its share, and fade the rest."""
        self._highlighted = target
        self._update_colors()

    def _is_highlighted(self, target: _Target) -> bool:
        """Whether a slice is the highlighted part, or (with None) its share."""
        if self._highlighted is None or self._highlighted[0] != target[0]:
            return False
        return target[1] in (self._highlighted[1], None)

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
            self._main_buttons.append(button)
            grid.addWidget(button, row, 0)
            grid.addWidget(label(format_amount(share.amount)), row, 1, right)
            percent = _percent(share.amount, self._total)
            grid.addWidget(label(percent, "muted"), row, 2, right)
        legend = QVBoxLayout()
        legend.setContentsMargins(0, 0, 0, 0)
        legend.addWidget(self.parts_switch)
        legend.addStretch()
        legend.addLayout(grid)
        legend.addStretch()
        return legend

    def _show_center(self, name: str, amount: Decimal) -> None:
        self._view.set_center(name, format_amount(amount))

    def _update_colors(self) -> None:
        surface = QColor(theme.colors.surface)
        gap = QPen(surface, 2)
        is_fading = self._highlighted is not None
        for position, (share, pie_slice) in enumerate(
            zip(self._shares, self._series.slices(), strict=True)
        ):
            is_on = self._is_highlighted((position, None))
            color = QColor(category_color(share.slot))
            fade = _FADE if is_fading and not is_on else 0
            pie_slice.setBrush(_mix(color, surface, fade))
            pie_slice.setPen(gap)
        for outer, pie_slice in zip(
            self._outer_slices, self._outer.slices(), strict=True
        ):
            color = _mix(QColor(category_color(outer.slot)), surface, outer.shade)
            is_on = self._is_highlighted(outer.target)
            fade = _FADE if is_fading and not is_on else 0
            pie_slice.setBrush(_mix(color, surface, fade))
            pie_slice.setPen(gap)
        for position, (share, button) in enumerate(
            zip(self._shares, self._main_buttons, strict=True)
        ):
            button.setIcon(category_dot(share.slot))
            # While one of its parts is hovered in the ring.
            _set_highlighted(button, self._is_highlighted((position, None)))


def _percent(amount: Decimal, total: Decimal) -> str:
    return f"{amount / total:.0%}".replace("%", f"{NO_BREAK_SPACE}%")


def _set_highlighted(button: Button, highlighted: bool) -> None:
    if bool(button.property("highlighted")) != highlighted:
        set_style_property(button, "highlighted", highlighted)


def _mix(color: QColor, other: QColor, share: float) -> QColor:
    """Return color with the given share of other mixed in."""
    return QColor.fromRgbF(
        *(
            (1 - share) * own + share * mixed
            for own, mixed in zip(
                (color.redF(), color.greenF(), color.blueF()),
                (other.redF(), other.greenF(), other.blueF()),
            )
        )
    )


class _RingView(QChartView):
    """A chart view with a name and a value in the middle of the ring."""

    def __init__(self, chart: QChart) -> None:
        super().__init__(chart)
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        # Fixed, so the ring does not change when the page around it does.
        self.setFixedSize(Size.RING, Size.RING)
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
