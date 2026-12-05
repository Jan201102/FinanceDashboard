"""View to manage categories (CAT-1) and to choose the algorithm (ALG-6)."""

from collections.abc import Callable
from functools import partial

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import QTreeWidget, QTreeWidgetItem

from finance_dashboard.backend.application.categorization_service import (
    CategorizationService,
)
from finance_dashboard.backend.application.category_service import CategoryService
from finance_dashboard.backend.application.envelope_service import EnvelopeService
from finance_dashboard.backend.application.ports import StorageError
from finance_dashboard.backend.domain.categories import Category
from finance_dashboard.frontend.design.controls import (
    Button,
    ComboBox,
    FormField,
    Variant,
)
from finance_dashboard.frontend.design.display import Card, EmptyState
from finance_dashboard.frontend.design.tables import category_dot
from finance_dashboard.frontend.design.theme import on_theme
from finance_dashboard.frontend.design.tokens import Size
from finance_dashboard.frontend.dialogs import (
    confirm_delete,
    run_dialog,
    show_problem,
    try_action,
)
from finance_dashboard.frontend.name_dialog import NameDialog
from finance_dashboard.frontend.presenters.categories import (
    color_slots,
    delete_consequence,
    delete_question,
    sorted_tree,
)
from finance_dashboard.frontend.view import View, row

CATEGORY_ROLE = Qt.ItemDataRole.UserRole


class ClickOnlyComboBox(ComboBox):
    """Ignores the mouse wheel, because a new algorithm is applied immediately."""

    def wheelEvent(self, event: QWheelEvent) -> None:
        event.ignore()


class CategoriesView(View):
    def __init__(
        self,
        categories: CategoryService,
        categorization: CategorizationService,
        envelopes: EnvelopeService,
    ) -> None:
        super().__init__("Kategorien")
        self.create_button = Button("Kategorie &anlegen", Variant.PRIMARY, "plus")
        self.set_main_action(self.create_button)
        self._categories = categories
        self._categorization = categorization
        self._envelopes = envelopes
        self._color_slots: dict[str, int] = {}

        self.create_sub_button = Button("&Unterkategorie anlegen", icon="plus")
        self.rename_button = Button("Um&benennen", icon="edit")
        self.delete_button = Button("&Löschen", icon="trash")
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setAccessibleName("Kategorien")
        self.tree.setIconSize(QSize(Size.DOT, Size.DOT))
        self.algorithm_box = ClickOnlyComboBox()
        for algorithm in categorization.algorithms:
            self.algorithm_box.addItem(algorithm.name, algorithm.id)
        self.content_card = self._create_content_card()
        self.empty_card = self._create_empty_card()
        self.body.addWidget(self.content_card, 1)
        self.body.addWidget(self.empty_card, 1)
        self.body.addWidget(self._create_algorithm_card())

        self.create_button.clicked.connect(self._create)
        self.create_sub_button.clicked.connect(self._create_subcategory)
        self.rename_button.clicked.connect(self._rename)
        self.delete_button.clicked.connect(self._delete)
        self.tree.itemSelectionChanged.connect(self._update_buttons)
        # Unlike currentIndexChanged, this is only emitted if the user chooses.
        self.algorithm_box.activated.connect(self._choose_algorithm)
        on_theme(self, self._update_dots)
        self._update_buttons()

    def refresh(self) -> None:
        categories = self._categories.categories()
        active_id = self._categorization.active_algorithm().id
        self._show_categories(categories)
        self.algorithm_box.setCurrentIndex(self.algorithm_box.findData(active_id))
        self.content_card.setVisible(bool(categories))
        self.create_button.setVisible(bool(categories))
        self.empty_card.setVisible(not categories)
        self._update_buttons()

    def _create_content_card(self) -> Card:
        card = Card()
        card.add(row(self.create_sub_button, self.rename_button, self.delete_button))
        card.add(self.tree)
        return card

    def _create_empty_card(self) -> Card:
        button = Button("Kategorie anlegen", Variant.PRIMARY, "plus")
        button.clicked.connect(self._create)
        card = Card()
        card.add(
            EmptyState(
                "tag",
                "Keine Kategorien",
                "Lege eine Kategorie an, um Umsätze zuzuordnen.",
                button,
            )
        )
        card.hide()
        return card

    def _create_algorithm_card(self) -> Card:
        card = Card("Automatische Zuordnung")
        card.add(
            FormField(
                "&Verfahren",
                self.algorithm_box,
                "Lernt aus allen Kategorien, die du selbst zuordnest.",
            )
        )
        return card

    def _show_categories(self, categories: tuple[Category, ...]) -> None:
        selected = self._selected_category()
        self._color_slots = color_slots(categories)
        self.tree.clear()
        for branch in sorted_tree(categories):
            main_item = self._add_item(self.tree.invisibleRootItem(), branch.main)
            for subcategory in branch.subcategories:
                self._add_item(main_item, subcategory)
        self.tree.expandAll()
        self._update_dots()
        for item in self._items():
            if selected and item.data(0, CATEGORY_ROLE).id == selected.id:
                self.tree.setCurrentItem(item)

    def _add_item(self, parent: QTreeWidgetItem, category: Category) -> QTreeWidgetItem:
        item = QTreeWidgetItem(parent, [category.name])
        item.setData(0, CATEGORY_ROLE, category)
        return item

    def _items(self) -> list[QTreeWidgetItem]:
        return self.tree.findItems(
            "", Qt.MatchFlag.MatchContains | Qt.MatchFlag.MatchRecursive
        )

    def _update_dots(self) -> None:
        for item in self._items():
            slot = self._color_slots[item.data(0, CATEGORY_ROLE).id]
            item.setIcon(0, category_dot(slot))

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
        self._enter_name("Kategorie anlegen", "Anlegen", "", self._categories.create)

    def _create_subcategory(self) -> None:
        main = self._selected_category()
        save = partial(self._categories.create, parent_id=main.id)
        self._enter_name(f"Unterkategorie von „{main.name}“", "Anlegen", "", save)

    def _rename(self) -> None:
        category = self._selected_category()
        save = partial(self._categories.rename, category.id)
        self._enter_name("Kategorie umbenennen", "Umbenennen", category.name, save)

    def _enter_name(
        self, title: str, action: str, name: str, save: Callable[[str], object]
    ) -> None:
        if run_dialog(NameDialog(title, action, name, save, self)):
            self.data_changed.emit()

    def _delete(self) -> None:
        (item,) = self.tree.selectedItems()
        category = item.data(0, CATEGORY_ROLE)
        deleted_ids = {category.id} | {
            item.child(i).data(0, CATEGORY_ROLE).id for i in range(item.childCount())
        }
        try:
            affected = self._envelopes.envelopes_counting(deleted_ids)
        except StorageError as error:
            show_problem(self, str(error))
            return
        consequence = delete_consequence(item.childCount(), affected)
        if confirm_delete(self, delete_question(category), consequence):
            try_action(self, partial(self._categories.delete, category.id))
            # Also after an error, because a part may have been deleted.
            self.data_changed.emit()

    def _choose_algorithm(self) -> None:
        algorithm_id = self.algorithm_box.currentData()
        try_action(self, partial(self._categorization.choose_algorithm, algorithm_id))
        self.data_changed.emit()
