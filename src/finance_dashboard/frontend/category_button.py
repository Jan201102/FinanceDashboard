"""Selection of a category for transactions."""

from collections.abc import Iterable

from PySide6.QtCore import Signal
from PySide6.QtGui import QAction

from finance_dashboard.backend.domain.categories import Category
from finance_dashboard.frontend.design.controls import Button, Menu
from finance_dashboard.frontend.design.tables import category_dot
from finance_dashboard.frontend.design.theme import on_theme
from finance_dashboard.frontend.presenters.categories import (
    UNASSIGNED_NAME,
    category_choices,
)

SUBCATEGORY_INDENT = " " * 6


class CategoryButton(Button):
    """Button with a menu of all categories."""

    category_chosen = Signal(object)
    """Contains the category ID, or None for unassigned."""

    def __init__(self) -> None:
        super().__init__("Kate&gorie zuordnen", icon="tag")
        self.setMenu(Menu(parent=self))
        self._categories: list[Category] | None = None

    def set_categories(self, categories: Iterable[Category]) -> None:
        categories = list(categories)
        # The menu must not be rebuilt while it handles the choice of the user.
        if categories == self._categories:
            return
        self._categories = categories
        self.menu().clear()
        for choice in category_choices(categories):
            indent = SUBCATEGORY_INDENT if choice.is_subcategory else ""
            self._add(indent + choice.name, choice.id, choice.color_slot)
        self.menu().addSeparator()
        self._add(UNASSIGNED_NAME, None, None)

    def _add(self, text: str, category_id: str | None, color_slot: int | None) -> None:
        # Otherwise, Qt uses & as the mark of a keyboard shortcut.
        action: QAction = self.menu().addAction(text.replace("&", "&&"))
        on_theme(action, lambda: action.setIcon(category_dot(color_slot)))
        action.triggered.connect(lambda: self.category_chosen.emit(category_id))
