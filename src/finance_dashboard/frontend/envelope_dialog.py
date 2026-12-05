"""Dialog to create or change an envelope (ENV-1, ENV-2)."""

from collections.abc import Callable, Collection
from decimal import Decimal

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import QLineEdit, QTreeWidget, QTreeWidgetItem, QWidget

from finance_dashboard.backend.application.envelope_service import EnvelopeDetails
from finance_dashboard.backend.application.errors import InvalidInputError
from finance_dashboard.frontend.design.controls import FormField
from finance_dashboard.frontend.design.tables import category_dot
from finance_dashboard.frontend.design.tokens import Size
from finance_dashboard.frontend.dialogs import FormDialog
from finance_dashboard.frontend.presenters.envelopes import CategoryOption
from finance_dashboard.frontend.presenters.formatting import (
    format_input_amount,
    parse_amount,
)

Save = Callable[[str, Decimal, Collection[str]], object]
ID_ROLE = Qt.ItemDataRole.UserRole


class EnvelopeDialog(FormDialog):
    """Calls save(name, budget, category_ids), which can reject the input."""

    def __init__(
        self,
        save: Save,
        details: EnvelopeDetails | None,
        options: list[CategoryOption],
        parent: QWidget,
    ) -> None:
        super().__init__(
            "Umschlag bearbeiten" if details else "Umschlag anlegen",
            "Speichern" if details else "Anlegen",
            parent,
        )
        self._save = save
        self.setMinimumWidth(460)
        self.name_edit = QLineEdit(details.envelope.name if details else "")
        self.budget_edit = QLineEdit(
            format_input_amount(details.envelope.budget) if details else ""
        )
        self.budget_edit.setPlaceholderText("z. B. 320,00")
        self.category_tree = QTreeWidget()
        self.category_tree.setHeaderHidden(True)
        self.category_tree.setIconSize(QSize(Size.DOT, Size.DOT))
        self.category_tree.setMinimumHeight(260)
        self._fill_categories(options, details.category_ids if details else set())

        self.name_field = FormField("&Name", self.name_edit)
        self.budget_field = FormField(
            "Monatliches &Budget in €",
            self.budget_edit,
            "Was übrig bleibt, verfällt am Monatsende.",
        )
        self.category_field = FormField(
            "&Kategorien",
            self.category_tree,
            "Eine Unterkategorie gehört zum Umschlag ihrer Hauptkategorie, "
            "wenn sie keinen eigenen hat.",
        )
        for field in (self.name_field, self.budget_field, self.category_field):
            self.body.addWidget(field)

    def chosen_category_ids(self) -> set[str]:
        return {
            item.data(0, ID_ROLE)
            for item in self._items()
            if item.checkState(0) == Qt.CheckState.Checked
        }

    def submit(self) -> None:
        budget = parse_amount(self.budget_edit.text())
        if budget is None:
            raise InvalidInputError("Gib einen Betrag wie 320,00 ein.", field="budget")
        self._save(self.name_edit.text(), budget, self.chosen_category_ids())

    def clear_errors(self) -> None:
        for field in (self.name_field, self.budget_field, self.category_field):
            field.set_error("")

    def show_error(self, error: InvalidInputError) -> None:
        fields = {"budget": self.budget_field, "categories": self.category_field}
        fields.get(error.field, self.name_field).set_error(str(error))

    def _fill_categories(
        self, options: list[CategoryOption], chosen_ids: Collection[str]
    ) -> None:
        main_item: QTreeWidgetItem | None = None
        for option in options:
            parent = main_item if option.is_subcategory and main_item else None
            item = QTreeWidgetItem(parent or self.category_tree, [option.name])
            if not option.is_subcategory:
                main_item = item
            item.setData(0, ID_ROLE, option.id)
            item.setIcon(0, category_dot(option.color_slot))
            if option.other_envelope:
                # Without a check box, but its subcategories stay available.
                item.setText(0, f"{option.name} (in „{option.other_envelope}“)")
                continue
            checked = option.id in chosen_ids
            item.setCheckState(
                0, Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked
            )
        self.category_tree.expandAll()

    def _items(self) -> list[QTreeWidgetItem]:
        return self.category_tree.findItems(
            "", Qt.MatchFlag.MatchContains | Qt.MatchFlag.MatchRecursive
        )
