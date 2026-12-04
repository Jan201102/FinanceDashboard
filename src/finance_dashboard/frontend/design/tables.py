"""Tables and the marks of categories in them."""

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QTableView

from finance_dashboard.frontend.design.theme import theme
from finance_dashboard.frontend.design.tokens import Size

AMOUNT_ALIGNMENT = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter


class DataTable(QTableView):
    """A table for reading rows. Models align amounts with `AMOUNT_ALIGNMENT`."""

    def __init__(self) -> None:
        super().__init__()
        self.setShowGrid(False)
        self.setIconSize(QSize(Size.DOT, Size.DOT))
        self.setWordWrap(False)
        self.setSelectionBehavior(QTableView.SelectionBehavior.SelectRows)
        self.setVerticalScrollMode(QTableView.ScrollMode.ScrollPerPixel)
        self.setTabKeyNavigation(False)  # Tab leaves the table, arrow keys move in it
        self.verticalHeader().hide()
        self.verticalHeader().setDefaultSectionSize(Size.ROW)
        header = self.horizontalHeader()
        header.setHighlightSections(False)
        header.setStretchLastSection(True)
        header.setDefaultAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )


def category_color(slot: int | None) -> str:
    """Return the color of a category. A category keeps its slot in all views.

    `None` is "Nicht zugeordnet".
    """
    if slot is None:
        return theme.colors.unassigned
    return theme.colors.categories[slot]


def category_dot(slot: int | None) -> QIcon:
    """Return the mark shown before the name of a category. Never use it alone."""
    return theme.icon("dot", category_color(slot))
