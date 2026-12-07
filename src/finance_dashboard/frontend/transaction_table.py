"""Table of transactions in which the user can set categories."""

from collections.abc import Iterable
from functools import partial
from typing import Protocol

from PySide6.QtCore import QPoint, Qt, Signal

from finance_dashboard.backend.application.categorization_service import (
    CategorizationService,
)
from finance_dashboard.backend.domain.categories import Category
from finance_dashboard.backend.domain.ledger import LedgerEntry
from finance_dashboard.frontend.category_button import CategoryButton
from finance_dashboard.frontend.dialogs import try_action
from finance_dashboard.frontend.presenters.columns import Column
from finance_dashboard.frontend.presenters.transactions import TRANSACTION_COLUMNS
from finance_dashboard.frontend.table import RowTable


class TransactionLike(Protocol):
    """A row of a transaction, as in the transaction list or in an analysis."""

    @property
    def id(self) -> str: ...

    @property
    def entry(self) -> LedgerEntry: ...


class TransactionTable[R: TransactionLike](RowTable[R]):
    """The category menu opens with the category button or a right click.

    The view that contains the table places the button.
    """

    data_changed = Signal()

    def __init__(
        self,
        categorization: CategorizationService,
        columns: tuple[Column[R], ...] = TRANSACTION_COLUMNS,  # type: ignore[assignment]
    ) -> None:
        super().__init__(columns, row_id=lambda row: row.id)
        self._categorization = categorization
        self.category_button = CategoryButton()
        self.enable_sorting(0, Qt.SortOrder.DescendingOrder)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)

        self.customContextMenuRequested.connect(self._open_menu)
        self.category_button.category_chosen.connect(self._set_category)
        self.selectionModel().selectionChanged.connect(self._update_button)
        self._update_button()

    def show_transactions(
        self, rows: Iterable[R], categories: Iterable[Category]
    ) -> None:
        self.category_button.set_categories(categories)
        self.set_rows(rows)
        self._update_button()

    def _update_button(self) -> None:
        self.category_button.setEnabled(
            any(row.entry.accepts_category for row in self.selected_rows())
        )

    def _open_menu(self, position: QPoint) -> None:
        if self.category_button.isEnabled():
            self.category_button.menu().popup(self.viewport().mapToGlobal(position))

    def _set_category(self, category_id: str | None) -> None:
        ids = {row.id for row in self.selected_rows() if row.entry.accepts_category}
        try_action(self, partial(self._categorization.set_category, ids, category_id))
        # Also after an error, because a part may have been saved.
        self.data_changed.emit()
