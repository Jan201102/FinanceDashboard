"""View to manage categories (CAT-1) and to choose the algorithm (ALG-6)."""

from collections.abc import Callable
from functools import partial

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from finance_dashboard.backend.application.categorization_service import (
    CategorizationService,
)
from finance_dashboard.backend.application.category_service import CategoryService
from finance_dashboard.backend.domain.categories import Category
from finance_dashboard.frontend.dialogs import confirm, run_dialog, try_action
from finance_dashboard.frontend.name_dialog import NameDialog
from finance_dashboard.frontend.presenters.categories import (
    delete_question,
    sorted_tree,
)

CATEGORY_ROLE = Qt.ItemDataRole.UserRole


class ClickOnlyComboBox(QComboBox):
    """Ignores the mouse wheel, because a new algorithm is applied immediately."""

    def wheelEvent(self, event: QWheelEvent) -> None:
        event.ignore()


class CategoriesView(QWidget):
    data_changed = Signal()

    def __init__(
        self, categories: CategoryService, categorization: CategorizationService
    ) -> None:
        super().__init__()
        self._categories = categories
        self._categorization = categorization

        self.create_button = QPushButton("&Neue Kategorie …")
        self.create_sub_button = QPushButton("Neue &Unterkategorie …")
        self.rename_button = QPushButton("Um&benennen …")
        self.delete_button = QPushButton("&Löschen …")
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.algorithm_box = ClickOnlyComboBox()
        for algorithm in categorization.algorithms:
            self.algorithm_box.addItem(algorithm.name, algorithm.id)

        self.create_button.clicked.connect(self._create)
        self.create_sub_button.clicked.connect(self._create_subcategory)
        self.rename_button.clicked.connect(self._rename)
        self.delete_button.clicked.connect(self._delete)
        self.tree.itemSelectionChanged.connect(self._update_buttons)
        # Unlike currentIndexChanged, this is only emitted if the user chooses.
        self.algorithm_box.activated.connect(self._choose_algorithm)

        self._add_layout()
        self._update_buttons()

    def refresh(self) -> None:
        selected = self._selected_category()
        self.tree.clear()
        for branch in sorted_tree(self._categories.categories()):
            main_item = self._add_item(self.tree.invisibleRootItem(), branch.main)
            for subcategory in branch.subcategories:
                self._add_item(main_item, subcategory)
        self.tree.expandAll()
        self._select(selected)
        active_id = self._categorization.active_algorithm().id
        self.algorithm_box.setCurrentIndex(self.algorithm_box.findData(active_id))
        self._update_buttons()

    def _add_layout(self) -> None:
        buttons = QHBoxLayout()
        for button in (
            self.create_button,
            self.create_sub_button,
            self.rename_button,
            self.delete_button,
        ):
            buttons.addWidget(button)
        buttons.addStretch()
        algorithm_label = QLabel("&Automatische Zuordnung:")
        algorithm_label.setBuddy(self.algorithm_box)
        algorithm_row = QHBoxLayout()
        algorithm_row.addWidget(algorithm_label)
        algorithm_row.addWidget(self.algorithm_box)
        algorithm_row.addWidget(
            QLabel("Lernt aus allen Kategorien, die Sie selbst zuordnen.")
        )
        algorithm_row.addStretch()
        layout = QVBoxLayout(self)
        layout.addLayout(buttons)
        layout.addWidget(self.tree)
        layout.addLayout(algorithm_row)

    def _add_item(self, parent: QTreeWidgetItem, category: Category) -> QTreeWidgetItem:
        item = QTreeWidgetItem(parent, [category.name])
        item.setData(0, CATEGORY_ROLE, category)
        return item

    def _select(self, category: Category | None) -> None:
        for item in self.tree.findItems(
            "", Qt.MatchFlag.MatchContains | Qt.MatchFlag.MatchRecursive
        ):
            if category and item.data(0, CATEGORY_ROLE).id == category.id:
                self.tree.setCurrentItem(item)

    def _selected_category(self) -> Category | None:
        items = self.tree.selectedItems()
        return items[0].data(0, CATEGORY_ROLE) if items else None

    def _update_buttons(self) -> None:
        category = self._selected_category()
        self.create_sub_button.setEnabled(
            category is not None and not category.parent_id
        )
        self.rename_button.setEnabled(category is not None)
        self.delete_button.setEnabled(category is not None)

    def _create(self) -> None:
        self._enter_name("Neue Kategorie", "", self._categories.create)

    def _create_subcategory(self) -> None:
        main = self._selected_category()
        save = partial(self._categories.create, parent_id=main.id)
        self._enter_name(f"Neue Unterkategorie von „{main.name}“", "", save)

    def _rename(self) -> None:
        category = self._selected_category()
        save = partial(self._categories.rename, category.id)
        self._enter_name("Kategorie umbenennen", category.name, save)

    def _enter_name(self, title: str, name: str, save: Callable[[str], object]) -> None:
        if run_dialog(NameDialog(title, name, save, self)):
            self.data_changed.emit()

    def _delete(self) -> None:
        (item,) = self.tree.selectedItems()
        category = item.data(0, CATEGORY_ROLE)
        if confirm(self, delete_question(category, item.childCount())):
            try_action(self, partial(self._categories.delete, category.id))
            # Also after an error, because a part may have been deleted.
            self.data_changed.emit()

    def _choose_algorithm(self) -> None:
        algorithm_id = self.algorithm_box.currentData()
        try_action(self, partial(self._categorization.choose_algorithm, algorithm_id))
        self.data_changed.emit()
