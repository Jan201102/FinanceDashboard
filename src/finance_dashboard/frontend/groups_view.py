"""Groups, their people, what they owe the user and the transactions that make up
those debts (GRP-1, GRP-5)."""

from collections.abc import Callable
from functools import partial

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QListWidget,
    QListWidgetItem,
    QVBoxLayout,
    QWidget,
)

from finance_dashboard.backend.application.account_service import AccountService
from finance_dashboard.backend.application.categorization_service import (
    CategorizationService,
)
from finance_dashboard.backend.application.category_service import CategoryService
from finance_dashboard.backend.application.deduction_service import DeductionService
from finance_dashboard.backend.application.ledger_service import LedgerService
from finance_dashboard.backend.application.refund_service import RefundService
from finance_dashboard.backend.application.sharing_service import (
    GroupDetails,
    SharingService,
)
from finance_dashboard.frontend.design.controls import Button, Variant
from finance_dashboard.frontend.design.display import Card, EmptyState, label
from finance_dashboard.frontend.design.tokens import Space
from finance_dashboard.frontend.dialogs import confirm_delete, run_dialog, try_action
from finance_dashboard.frontend.name_dialog import NameDialog
from finance_dashboard.frontend.presenters.formatting import format_transaction_count
from finance_dashboard.frontend.presenters.sharing import DEBT_COLUMNS, debt_summary
from finance_dashboard.frontend.presenters.transactions import create_rows
from finance_dashboard.frontend.table import RowTable
from finance_dashboard.frontend.transaction_actions import TransactionActions
from finance_dashboard.frontend.transaction_table import TransactionTable
from finance_dashboard.frontend.view import View, row

GROUP_ROLE = Qt.ItemDataRole.UserRole
# Longer lists of transactions scroll inside their card.
MAX_TRANSACTION_ROWS = 15


class GroupsView(View):
    def __init__(
        self,
        accounts: AccountService,
        ledger: LedgerService,
        categories: CategoryService,
        categorization: CategorizationService,
        refunds: RefundService,
        deductions: DeductionService,
        sharing: SharingService,
    ) -> None:
        super().__init__("Gruppen")
        self.create_button = Button("Gruppe &anlegen", Variant.PRIMARY, "plus")
        self.set_main_action(self.create_button)
        self._accounts = accounts
        self._ledger = ledger
        self._categories = categories
        self._sharing = sharing
        self._groups: list[GroupDetails] = []

        self.group_list = QListWidget()
        self.group_list.setAccessibleName("Gruppen")
        self.rename_group_button = Button("Um&benennen", icon="edit")
        self.delete_group_button = Button("&Löschen", icon="trash")
        self.add_person_button = Button("&Person hinzufügen", icon="plus")
        self.rename_person_button = Button("Person umbe&nennen", icon="edit")
        self.delete_person_button = Button("Person l&öschen", icon="trash")
        self.people_title = label("", "heading")
        self.summary_label = label("", "muted")
        self.debt_table = RowTable(DEBT_COLUMNS, row_id=lambda debt: debt.person.id)
        self.debt_table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )
        # The same table and actions as in the transaction list.
        self.transactions_title = label("", "heading")
        self.transaction_table = TransactionTable(categorization)
        self.actions_button = TransactionActions(
            self.transaction_table, ledger, categories, refunds, deductions, sharing
        )
        self.count_label = label("", "muted")
        self.no_transactions_label = label(
            "Noch keine Umsätze in dieser Gruppe. Teile eine Ausgabe unter „Umsätze“ "
            "mit „Mit Gruppe teilen“.",
            "muted",
            wrap=True,
        )
        self.content = QHBoxLayout()
        self.content.setSpacing(Space.L)
        self.content.addWidget(self._create_group_card(), 1)
        self.content.addWidget(self._create_group_details(), 3)
        self.empty_card = self._create_empty_card()
        self.body.addLayout(self.content, 1)
        self.body.addWidget(self.empty_card, 1)

        self.create_button.clicked.connect(self._create_group)
        self.rename_group_button.clicked.connect(self._rename_group)
        self.delete_group_button.clicked.connect(self._delete_group)
        self.add_person_button.clicked.connect(self._add_person)
        self.rename_person_button.clicked.connect(self._rename_person)
        self.delete_person_button.clicked.connect(self._delete_person)
        self.group_list.currentRowChanged.connect(
            lambda _: try_action(self, self._show_group)
        )
        self.debt_table.selectionModel().selectionChanged.connect(self._update_buttons)
        self.transaction_table.data_changed.connect(self.data_changed)
        self.actions_button.data_changed.connect(self.data_changed)

    def refresh(self) -> None:
        selected = self._selected_group()
        self._groups = self._sharing.groups()
        self.group_list.blockSignals(True)
        self.group_list.clear()
        for details in self._groups:
            item = QListWidgetItem(details.group.name)
            item.setData(GROUP_ROLE, details.group.id)
            self.group_list.addItem(item)
        ids = [details.group.id for details in self._groups]
        position = (
            ids.index(selected.group.id) if selected and selected.group.id in ids else 0
        )
        self.group_list.setCurrentRow(position if ids else -1)
        self.group_list.blockSignals(False)
        has_groups = bool(self._groups)
        for index in range(self.content.count()):
            self.content.itemAt(index).widget().setVisible(has_groups)
        self.create_button.setVisible(has_groups)
        self.empty_card.setVisible(not has_groups)
        self._show_group()

    def _create_group_card(self) -> Card:
        card = Card()
        card.add(row(self.rename_group_button, self.delete_group_button))
        card.add(self.group_list)
        return card

    def _create_group_details(self) -> QWidget:
        """The people of the group above its transactions."""
        details = QWidget()
        layout = QVBoxLayout(details)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(Space.L)
        layout.addWidget(self._create_people_card())
        layout.addWidget(self._create_transactions_card())
        layout.addStretch()
        return details

    def _create_transactions_card(self) -> Card:
        card = Card()
        card.add(self.transactions_title)
        toolbar = row(self.transaction_table.category_button, self.actions_button)
        toolbar.addWidget(self.count_label)
        card.add(toolbar)
        card.add(self.transaction_table)
        card.add(self.no_transactions_label)
        return card

    def _create_people_card(self) -> Card:
        card = Card()
        card.add(self.people_title)
        card.add(
            row(
                self.add_person_button,
                self.rename_person_button,
                self.delete_person_button,
            )
        )
        card.add(self.debt_table)
        card.add(self.summary_label)
        return card

    def _create_empty_card(self) -> Card:
        button = Button("Gruppe anlegen", Variant.PRIMARY, "plus")
        button.clicked.connect(self._create_group)
        card = Card()
        card.add(
            EmptyState(
                "group",
                "Noch keine Gruppen",
                "Lege eine Gruppe wie „WG“ oder „Urlaub“ an und füge die Personen hinzu, "
                "mit denen du Ausgaben teilst.",
                button,
            )
        )
        card.hide()
        return card

    def _selected_group(self) -> GroupDetails | None:
        position = self.group_list.currentRow()
        return self._groups[position] if 0 <= position < len(self._groups) else None

    def _show_group(self) -> None:
        details = self._selected_group()
        if details is None:
            self.debt_table.set_rows([])
            self.transaction_table.set_rows([])
            self._update_buttons()
            return
        debts = self._sharing.debts(details.group.id)
        self.people_title.setText(f"Personen in „{details.group.name}“")
        self.debt_table.set_rows(debts)
        self.debt_table.fit_to_rows()
        self.summary_label.setText(
            debt_summary(debts) if debts else "Füge die erste Person hinzu."
        )
        self._show_transactions(details)
        self._update_buttons()

    def _show_transactions(self, details: GroupDetails) -> None:
        ids = self._sharing.transaction_ids(details.group.id)
        entries = [e for e in self._ledger.entries() if e.transaction.id in ids]
        categories = self._categories.categories()
        rows = create_rows(entries, self._accounts.accounts(), categories)
        self.transactions_title.setText(f"Umsätze in „{details.group.name}“")
        self.transaction_table.show_transactions(rows, categories)
        self.transaction_table.fit_to_rows(MAX_TRANSACTION_ROWS)
        self.count_label.setText(format_transaction_count(len(rows)))
        self.actions_button.update_actions()
        has_rows = bool(rows)
        self.transaction_table.setVisible(has_rows)
        self.count_label.setVisible(has_rows)
        self.no_transactions_label.setVisible(not has_rows)

    def _update_buttons(self) -> None:
        has_group = self._selected_group() is not None
        has_person = bool(self.debt_table.selected_rows())
        for button in (
            self.rename_group_button,
            self.delete_group_button,
            self.add_person_button,
        ):
            button.setEnabled(has_group)
        self.rename_person_button.setEnabled(has_person)
        self.delete_person_button.setEnabled(has_person)

    def _enter_name(
        self, title: str, action: str, name: str, save: Callable[[str], object]
    ) -> None:
        if run_dialog(NameDialog(title, action, name, save, self)):
            self.data_changed.emit()

    def _create_group(self) -> None:
        self._enter_name("Gruppe anlegen", "Anlegen", "", self._sharing.create_group)

    def _rename_group(self) -> None:
        group = self._selected_group().group
        save = partial(self._sharing.rename_group, group.id)
        self._enter_name("Gruppe umbenennen", "Umbenennen", group.name, save)

    def _delete_group(self) -> None:
        group = self._selected_group().group
        if confirm_delete(
            self,
            f"Gruppe „{group.name}“ löschen?",
            "Ihre Personen werden ebenfalls gelöscht.",
        ) and try_action(self, partial(self._sharing.delete_group, group.id)):
            self.data_changed.emit()

    def _add_person(self) -> None:
        group = self._selected_group().group
        save = partial(self._sharing.add_person, group.id)
        self._enter_name(f"Person in „{group.name}“", "Hinzufügen", "", save)

    def _rename_person(self) -> None:
        (debt,) = self.debt_table.selected_rows()
        save = partial(self._sharing.rename_person, debt.person.id)
        self._enter_name("Person umbenennen", "Umbenennen", debt.person.name, save)

    def _delete_person(self) -> None:
        (debt,) = self.debt_table.selected_rows()
        if confirm_delete(
            self,
            f"„{debt.person.name}“ löschen?",
            "Das geht nur, wenn die Person keine Anteile und Rückzahlungen hat.",
        ) and try_action(self, partial(self._sharing.delete_person, debt.person.id)):
            self.data_changed.emit()
