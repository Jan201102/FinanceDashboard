"""Description of table columns."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from unicodedata import normalize


@dataclass(frozen=True)
class Column[T]:
    """A column for rows of type T. Sorted by the text if there is no sort key."""

    title: str
    text: Callable[[T], str]
    width: int
    sort_key: Callable[[T], Any] | None = None
    is_right_aligned: bool = False

    def key(self, row: T) -> Any:
        if self.sort_key:
            return self.sort_key(row)
        # Separates the dots from umlauts, so that ä is sorted as a and not after z.
        return normalize("NFD", self.text(row).casefold())
