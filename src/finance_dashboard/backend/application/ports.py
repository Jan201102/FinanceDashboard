"""Interfaces between the use cases and the outside, implemented by the adapters."""

from collections.abc import Iterable, Sequence
from typing import Protocol

from finance_dashboard.backend.domain.statements import Statement
from finance_dashboard.backend.domain.transactions import (
    LabeledTransaction,
    Transaction,
)


class StorageError(Exception):
    """Data cannot be read or saved. The message is in German for display."""


class Repository[T](Protocol):
    """Stores all items of one type."""

    def load(self) -> tuple[T, ...]:
        """Return all items in the saved order, or raise StorageError."""
        ...

    def save(self, items: Iterable[T]) -> None:
        """Replace all items, or keep the previous ones and raise StorageError."""
        ...


class StatementFormat(Protocol):
    """Export format of a bank (IMP-3)."""

    name: str
    """Name shown to the user."""

    def parse(self, content: bytes) -> Statement:
        """Parse a whole file or raise InvalidStatementError with all problems."""
        ...


class Categorizer(Protocol):
    """Result of training a categorization algorithm."""

    def suggest(self, transaction: Transaction) -> str | None:
        """Return a category ID from the examples, or None if not sure (ALG-2)."""
        ...


class CategorizationAlgorithm(Protocol):
    """Interchangeable way to learn categories (ALG-5)."""

    id: str
    """Permanent identifier, stored in the settings."""

    name: str
    """Name shown to the user."""

    def train(self, examples: Sequence[LabeledTransaction]) -> Categorizer:
        """Learn from all categories set by hand so far. There may be none."""
        ...
