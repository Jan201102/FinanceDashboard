"""Read-only, sortable table that is described by columns."""

from collections.abc import Callable, Hashable, Iterable
from typing import Any

from PySide6.QtCore import (
    QAbstractTableModel,
    QItemSelection,
    QItemSelectionModel,
    QModelIndex,
    Qt,
)
from PySide6.QtGui import QColor

from finance_dashboard.frontend.design.tables import (
    AMOUNT_ALIGNMENT,
    DataTable,
    category_dot,
)
from finance_dashboard.frontend.design.theme import theme
from finance_dashboard.frontend.presenters.columns import Column

NO_PARENT = QModelIndex()


class RowTableModel[T](QAbstractTableModel):
    def __init__(self, columns: tuple[Column[T], ...]) -> None:
        super().__init__()
        self._columns = columns
        self._rows: list[T] = []
        self._sort_column = -1
        self._sort_order = Qt.SortOrder.AscendingOrder

    def rows(self) -> list[T]:
        """Return the rows in the displayed order."""
        return self._rows

    def set_rows(self, rows: Iterable[T]) -> None:
        self.beginResetModel()
        self._rows = list(rows)
        self._sort_rows()
        self.endResetModel()

    def rowCount(self, parent: QModelIndex = NO_PARENT) -> int:
        return 0 if parent.isValid() else len(self._rows)

    def columnCount(self, parent: QModelIndex = NO_PARENT) -> int:
        return 0 if parent.isValid() else len(self._columns)

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole) -> Any:
        column = self._columns[index.column()]
        row = self._rows[index.row()]
        if role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.ToolTipRole):
            return column.text(row)
        if role == Qt.ItemDataRole.DecorationRole and (mark := column.mark(row)):
            return category_dot(mark.color_slot)
        if role == Qt.ItemDataRole.ForegroundRole and column.is_income(row):
            return QColor(theme.colors.positive)
        if role == Qt.ItemDataRole.TextAlignmentRole:
            return _alignment(column)
        return None

    def headerData(
        self,
        section: int,
        orientation: Qt.Orientation,
        role: int = Qt.ItemDataRole.DisplayRole,
    ) -> Any:
        if orientation == Qt.Orientation.Horizontal:
            if role == Qt.ItemDataRole.DisplayRole:
                return self._columns[section].title
            if role == Qt.ItemDataRole.TextAlignmentRole:
                return _alignment(self._columns[section])
        return None

    def sort(
        self, column: int, order: Qt.SortOrder = Qt.SortOrder.AscendingOrder
    ) -> None:
        self.layoutAboutToBeChanged.emit()
        self._sort_column = column
        self._sort_order = order
        # Qt stores the selection as persistent indexes, which have to move as well.
        old_indexes = self.persistentIndexList()
        moved_rows = [self._rows[index.row()] for index in old_indexes]
        self._sort_rows()
        positions = {id(row): position for position, row in enumerate(self._rows)}
        new_indexes = [
            self.index(positions[id(row)], index.column())
            for row, index in zip(moved_rows, old_indexes)
        ]
        self.changePersistentIndexList(old_indexes, new_indexes)
        self.layoutChanged.emit()

    def _sort_rows(self) -> None:
        if self._sort_column >= 0:
            self._rows.sort(
                key=self._columns[self._sort_column].key,
                reverse=self._sort_order == Qt.SortOrder.DescendingOrder,
            )


class RowTable[T](DataTable):
    """Keeps the selected and the current row if row_id identifies the rows."""

    def __init__(
        self,
        columns: tuple[Column[T], ...],
        row_id: Callable[[T], Hashable] | None = None,
    ) -> None:
        super().__init__()
        self._row_id = row_id
        self._model = RowTableModel(columns)
        self.setModel(self._model)
        for position, column in enumerate(columns):
            self.setColumnWidth(position, column.width)

    def rows(self) -> list[T]:
        return self._model.rows()

    def set_rows(self, rows: Iterable[T]) -> None:
        if self._row_id is None:
            self._model.set_rows(rows)
            return
        old_ids = [self._row_id(row) for row in self.rows()]
        selected_ids = {self._row_id(row) for row in self.selected_rows()}
        current = self.currentIndex()
        position, column = current.row(), current.column()

        self._model.set_rows(rows)
        new_ids = [self._row_id(row) for row in self.rows()]
        if position >= 0 and new_ids:
            current_id = _next_existing(old_ids[position:], new_ids)
            # If the selected rows are gone, the user can continue with the next one.
            if old_ids[position] in selected_ids and selected_ids.isdisjoint(new_ids):
                selected_ids = {current_id}
            self._set_current(new_ids.index(current_id), column)
        self._select_ids(selected_ids)

    def fit_to_rows(self) -> None:
        """Take only the height of the rows, for short tables inside a card."""
        rows = self._model.rowCount() * self.verticalHeader().defaultSectionSize()
        self.setFixedHeight(self.horizontalHeader().sizeHint().height() + rows + 2)

    def enable_sorting(self, column: int, order: Qt.SortOrder) -> None:
        """Let the user sort, starting with the given column."""
        self.horizontalHeader().setSortIndicator(column, order)
        self.setSortingEnabled(True)

    def selected_rows(self) -> list[T]:
        rows = self._model.rows()
        return [rows[index.row()] for index in self.selectionModel().selectedRows()]

    def _select_ids(self, ids: set[Hashable]) -> None:
        # One combined selection, because each change notifies the whole view.
        selection = QItemSelection()
        for position, row in enumerate(self._model.rows()):
            if self._row_id(row) in ids:
                index = self._model.index(position, 0)
                selection.select(index, index)
        flags = QItemSelectionModel.SelectionFlag
        self.selectionModel().select(selection, flags.Select | flags.Rows)

    def _set_current(self, position: int, column: int) -> None:
        """Keep the place for the keyboard and for Shift+click, without scrolling."""
        has_auto_scroll = self.hasAutoScroll()
        self.setAutoScroll(False)
        self.selectionModel().setCurrentIndex(
            self._model.index(position, column),
            QItemSelectionModel.SelectionFlag.NoUpdate,
        )
        self.setAutoScroll(has_auto_scroll)


def _next_existing(candidates: list[Hashable], ids: list[Hashable]) -> Hashable:
    """Return the first candidate that still exists, or the last ID."""
    existing = set(ids)
    return next((id_ for id_ in candidates if id_ in existing), ids[-1])


def _alignment(column: Column) -> Qt.AlignmentFlag:
    if column.is_right_aligned:
        return AMOUNT_ALIGNMENT
    return Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
