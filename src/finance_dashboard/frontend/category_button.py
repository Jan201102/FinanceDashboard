"""Selection of a category for transactions."""

from collections.abc import Iterable

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QMenu, QPushButton

from finance_dashboard.backend.domain.categories import Category
from finance_dashboard.frontend.presenters.categories import (
    UNASSIGNED_NAME,
    category_choices,
)

SUBCATEGORY_INDENT = " " * 6


class CategoryButton(QPushButton):
    """Button with a menu of all categories."""

    category_chosen = Signal(object)
    """Contains the category ID, or None for unassigned."""

    def __init__(self) -> None:
        super().__init__("Kate&gorie zuordnen")
        self.setMenu(QMenu(self))
        self._categories: list[Category] | None = None

    def set_categories(self, categories: Iterable[Category]) -> None:
        categories = list(categories)
        # The menu must not be rebuilt while it handles the choice of the user.
        if categories == self._categories:
            return
        self._categories = categories
        menu = self.menu()
        menu.clear()
        for choice in category_choices(categories):
            indent = SUBCATEGORY_INDENT if choice.is_subcategory else ""
            self._add(indent + choice.name, choice.id)
        menu.addSeparator()
        self._add(UNASSIGNED_NAME, None)

    def _add(self, text: str, category_id: str | None) -> None:
        # Otherwise, Qt uses & as the mark of a keyboard shortcut.
        action = self.menu().addAction(text.replace("&", "&&"))
        action.triggered.connect(lambda: self.category_chosen.emit(category_id))
