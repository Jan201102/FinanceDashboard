"""Description of table columns."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from finance_dashboard.frontend.presenters.formatting import text_sort_key


@dataclass(frozen=True)
class Column[T]:
    """A column for rows of type T. Sorted by the text if there is no sort key."""

    title: str
    text: Callable[[T], str]
    width: int
    sort_key: Callable[[T], Any] | None = None
    is_right_aligned: bool = False

    def key(self, row: T) -> Any:
        return self.sort_key(row) if self.sort_key else text_sort_key(self.text(row))
