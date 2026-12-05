"""Pie chart of the spending per main category (ANA-3)."""

from collections.abc import Callable

from PySide6.QtWidgets import QWidget

from finance_dashboard.frontend.design.charts import CategoryChart, CategoryShare
from finance_dashboard.frontend.presenters.analysis import Share


class PieChart:
    name = "Kreis"

    def create(
        self, shares: list[Share], on_click: Callable[[str | None], None]
    ) -> QWidget:
        chart = CategoryChart(
            [CategoryShare(s.name, s.amount, s.color_slot) for s in shares]
        )
        chart.category_clicked.connect(lambda position: on_click(shares[position].key))
        return chart


CHART = PieChart()
