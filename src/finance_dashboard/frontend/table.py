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
from PySide6.QtWidgets import QAbstractItemView, QTableView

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
        if role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.ToolTipRole):
            return column.text(self._rows[index.row()])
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


class RowTable[T](QTableView):
    """Keeps the selection when the rows are replaced if row_id identifies them."""

    def __init__(
        self,
        columns: tuple[Column[T], ...],
        row_id: Callable[[T], Hashable] | None = None,
    ) -> None:
        super().__init__()
        self._row_id = row_id
        self._model = RowTableModel(columns)
        self.setModel(self._model)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setAlternatingRowColors(True)
        self.setWordWrap(False)
        self.setTabKeyNavigation(False)
        self.verticalHeader().hide()
        self.horizontalHeader().setHighlightSections(False)
        self.horizontalHeader().setStretchLastSection(True)
        for position, column in enumerate(columns):
            self.setColumnWidth(position, column.width)

    def rows(self) -> list[T]:
        return self._model.rows()

    def set_rows(self, rows: Iterable[T]) -> None:
        if self._row_id is None:
            self._model.set_rows(rows)
            return
        selected_ids = {self._row_id(row) for row in self.selected_rows()}
        self._model.set_rows(rows)
        self._select_ids(selected_ids)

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


def _alignment(column: Column) -> Qt.AlignmentFlag:
    horizontal = (
        Qt.AlignmentFlag.AlignRight
        if column.is_right_aligned
        else Qt.AlignmentFlag.AlignLeft
    )
    return horizontal | Qt.AlignmentFlag.AlignVCenter
