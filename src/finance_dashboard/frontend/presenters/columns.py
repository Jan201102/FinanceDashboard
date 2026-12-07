"""Description of table columns."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from finance_dashboard.frontend.presenters.formatting import text_sort_key


@dataclass(frozen=True)
class CategoryMark:
    """Colored dot before the name of a category. No slot means unassigned."""

    color_slot: int | None


def _no_mark(row: Any) -> None:
    return None


def _not_income(row: Any) -> bool:
    return False


@dataclass(frozen=True)
class Column[T]:
    """A column for rows of type T. Sorted by the text if there is no sort key."""

    title: str
    text: Callable[[T], str]
    width: int
    sort_key: Callable[[T], Any] | None = None
    is_right_aligned: bool = False
    mark: Callable[[T], CategoryMark | None] = _no_mark
    is_income: Callable[[T], bool] = _not_income

    def key(self, row: T) -> Any:
        return self.sort_key(row) if self.sort_key else text_sort_key(self.text(row))
