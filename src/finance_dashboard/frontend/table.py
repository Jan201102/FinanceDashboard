"""Read-only, sortable table that is described by columns, optionally with a
checkbox in front of each row."""

from collections.abc import Callable, Hashable, Iterable
from typing import Any

from PySide6.QtCore import (
    QAbstractTableModel,
    QItemSelection,
    QItemSelectionModel,
    QModelIndex,
    Qt,
    Signal,
)
from PySide6.QtGui import QColor, QKeyEvent, QResizeEvent

from finance_dashboard.frontend.design.tables import (
    AMOUNT_ALIGNMENT,
    DataTable,
    category_dot,
)
from finance_dashboard.frontend.design.theme import theme
from finance_dashboard.frontend.presenters.columns import Column

NO_PARENT = QModelIndex()
CHECK_COLUMN_WIDTH = 44


class RowTableModel[T](QAbstractTableModel):
    """With row_id, column 0 shows a checkbox per row. The checks are kept by ID, so
    that they survive sorting and new rows."""

    checked_changed = Signal()

    def __init__(
        self,
        columns: tuple[Column[T], ...],
        row_id: Callable[[T], Hashable] | None = None,
    ) -> None:
        super().__init__()
        self._columns = columns
        self._row_id = row_id
        self._offset = 0 if row_id is None else 1
        self._checked: set[Hashable] = set()
        self._rows: list[T] = []
        self._sort_column = -1
        self._sort_order = Qt.SortOrder.AscendingOrder

    def checked_ids(self) -> set[Hashable]:
        """Return the IDs of the checked rows, also of those not shown now."""
        return set(self._checked)

    def set_checked(self, ids: Iterable[Hashable]) -> None:
        self._checked = set(ids)
        self._checks_changed()

    def toggle(self, position: int) -> None:
        assert self._row_id is not None
        self._checked ^= {self._row_id(self._rows[position])}
        self._checks_changed()

    def _checks_changed(self) -> None:
        if self._rows:
            last = self.index(len(self._rows) - 1, 0)
            self.dataChanged.emit(
                self.index(0, 0), last, [Qt.ItemDataRole.CheckStateRole]
            )
        self.checked_changed.emit()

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
        return 0 if parent.isValid() else self._offset + len(self._columns)

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole) -> Any:
        row = self._rows[index.row()]
        if index.column() < self._offset:
            return self._check_data(row, role)
        column = self._columns[index.column() - self._offset]
        if role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.ToolTipRole):
            return column.text(row)
        if role == Qt.ItemDataRole.DecorationRole and (mark := column.mark(row)):
            return category_dot(mark.color_slot)
        if role == Qt.ItemDataRole.ForegroundRole and column.is_income(row):
            return QColor(theme.colors.positive)
        if role == Qt.ItemDataRole.TextAlignmentRole:
            return _alignment(column)
        return None

    def _check_data(self, row: T, role: int) -> Any:
        assert self._row_id is not None
        is_checked = self._row_id(row) in self._checked
        if role == Qt.ItemDataRole.CheckStateRole:
            return Qt.CheckState.Checked if is_checked else Qt.CheckState.Unchecked
        if role == Qt.ItemDataRole.AccessibleTextRole:
            return "Gewählt" if is_checked else "Nicht gewählt"
        return None

    def headerData(
        self,
        section: int,
        orientation: Qt.Orientation,
        role: int = Qt.ItemDataRole.DisplayRole,
    ) -> Any:
        if orientation != Qt.Orientation.Horizontal:
            return None
        if section < self._offset:
            if role == Qt.ItemDataRole.ToolTipRole:
                return "Gewählte zuerst"
            return None
        column = self._columns[section - self._offset]
        if role == Qt.ItemDataRole.DisplayRole:
            return column.title
        if role == Qt.ItemDataRole.TextAlignmentRole:
            return _alignment(column)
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
        if self._sort_column < 0:
            return
        if self._sort_column < self._offset:
            assert self._row_id is not None
            row_id = self._row_id
            key: Callable[[T], Any] = lambda row: row_id(row) not in self._checked
        else:
            key = self._columns[self._sort_column - self._offset].key
        self._rows.sort(
            key=key, reverse=self._sort_order == Qt.SortOrder.DescendingOrder
        )


class RowTable[T](DataTable):
    """Keeps the selected and the current row if row_id identifies the rows.

    A checkable table shows a checkbox in front of each row, which needs row_id.
    Clicking a row or pressing Space toggles it.
    """

    checked_changed = Signal()

    def __init__(
        self,
        columns: tuple[Column[T], ...],
        row_id: Callable[[T], Hashable] | None = None,
        checkable: bool = False,
    ) -> None:
        super().__init__()
        if checkable and row_id is None:
            raise ValueError("A checkable table needs row_id.")
        self._row_id = row_id
        self._model = RowTableModel(columns, row_id if checkable else None)
        self.setModel(self._model)
        widths = [column.width for column in columns]
        if checkable:
            widths.insert(0, CHECK_COLUMN_WIDTH)
            self.clicked.connect(lambda index: self._model.toggle(index.row()))
            self._model.checked_changed.connect(self.checked_changed)
        self._is_checkable = checkable
        # Whether the height follows the rows, and up to how many (None for all).
        self._fits_rows = False
        self._max_rows: int | None = None
        for position, width in enumerate(widths):
            self.setColumnWidth(position, width)

    def checked_ids(self) -> set[Hashable]:
        return self._model.checked_ids()

    def set_checked(self, ids: Iterable[Hashable]) -> None:
        self._model.set_checked(ids)

    def toggle(self, position: int) -> None:
        """Toggle the check of the row at the displayed position."""
        self._model.toggle(position)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        current = self.currentIndex()
        if self._is_checkable and event.key() == Qt.Key.Key_Space and current.isValid():
            self._model.toggle(current.row())
            return
        super().keyPressEvent(event)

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

    def fit_to_rows(self, max_rows: int | None = None) -> None:
        """Take only the height of the rows, for short tables inside a card. Beyond
        max_rows, the table scrolls.

        If the columns are wider than the table, the height includes the horizontal
        scroll bar, so that it does not cover the last row. It is updated on resizing.
        """
        self._fits_rows = True
        self._max_rows = max_rows
        self._fit_height()

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        if self._fits_rows and event.size().width() != event.oldSize().width():
            self._fit_height()

    def _fit_height(self) -> None:
        count = self._model.rowCount()
        width = self.width() - 2
        if self._max_rows is not None and count > self._max_rows:
            count = self._max_rows
            # The rows scroll, and their scroll bar takes width from the columns.
            width -= self.verticalScrollBar().sizeHint().width()
        height = self.horizontalHeader().sizeHint().height() + 2
        height += count * self.verticalHeader().defaultSectionSize()
        if self.horizontalHeader().length() > width:
            height += self.horizontalScrollBar().sizeHint().height()
        self.setFixedHeight(height)

    def enable_sorting(
        self, column: int = -1, order: Qt.SortOrder = Qt.SortOrder.AscendingOrder
    ) -> None:
        """Let the user sort, starting with the given column, or with the order of
        the rows for -1."""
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
