"""Pie chart of the spending per main category (ANA-3), optionally with an outer ring
of the subcategories."""

from PySide6.QtWidgets import QWidget

from finance_dashboard.frontend.charts import ClickHandler
from finance_dashboard.frontend.design.charts import (
    CategoryChart,
    CategoryPart,
    CategoryShare,
)
from finance_dashboard.frontend.presenters.analysis import PartRow, Share


class PieChart:
    name = "Kreis"

    def __init__(self) -> None:
        # Kept here, because the view creates a new chart for every period. Each view
        # has its own PieChart, so views and tests do not share it.
        self.show_parts = False

    def create(self, shares: list[Share], on_click: ClickHandler) -> QWidget:
        chart = CategoryChart(
            [
                CategoryShare(
                    s.name,
                    s.amount,
                    s.color_slot,
                    tuple(_part(s, p) for p in s.parts),
                )
                for s in shares
            ],
            show_parts=self.show_parts,
        )
        chart.category_clicked.connect(
            lambda position: on_click(shares[position].key, None)
        )
        chart.part_clicked.connect(
            lambda position, index: on_click(
                shares[position].key, shares[position].parts[index].category_id
            )
        )
        chart.parts_toggled.connect(self._remember)
        return chart

    def _remember(self, show_parts: bool) -> None:
        self.show_parts = show_parts


def _part(share: Share, part: PartRow) -> CategoryPart:
    return CategoryPart(part.name, part.amount, is_main=part.category_id == share.key)


CHART = PieChart
