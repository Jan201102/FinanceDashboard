"""Own spending per category and own income in a month or a year (ANA-2 to ANA-7)."""

from collections import defaultdict
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from finance_dashboard.backend.domain.categories import Category, category_tree
from finance_dashboard.backend.domain.ledger import EntryKind, EntryPart, LedgerEntry

# Income and transfers are no spending. Refunds reduce it (ANA-4, ANA-5).
SPENDING_KINDS = (EntryKind.EXPENSE, EntryKind.REFUND)
# Deductions reduce the income (ANA-7, ANA-8).
INCOME_KINDS = (EntryKind.INCOME, EntryKind.DEDUCTION)


@dataclass(frozen=True)
class Period:
    """A month, or a whole year if the month is None."""

    year: int
    month: int | None = None

    @classmethod
    def containing(cls, day: date, whole_year: bool) -> "Period":
        return cls(day.year, None if whole_year else day.month)

    def contains(self, day: date) -> bool:
        return day.year == self.year and self.month in (None, day.month)

    def previous(self) -> "Period":
        return self._moved(-1)

    def next(self) -> "Period":
        return self._moved(1)

    def _moved(self, step: int) -> "Period":
        if self.month is None:
            return Period(self.year + step)
        years, month_index = divmod(self.month - 1 + step, 12)
        return Period(self.year + years, month_index + 1)


@dataclass(frozen=True)
class PartSpending:
    """Spending of a subcategory, or of the main category itself."""

    category: Category
    amount: Decimal


@dataclass(frozen=True)
class MainSpending:
    """Own spending of a main category with its parts, or of unassigned for None.

    The amounts can be zero or negative if refunds outweigh the spending.
    """

    main: Category | None
    amount: Decimal
    parts: tuple[PartSpending, ...]


@dataclass(frozen=True)
class Contribution:
    """What one transaction adds to the spending of a category in a period.

    The amount is the own spending: positive for an expense, negative for the parts
    of a refund. A refund counts on the days of its purchases (ANA-5), so it has one
    day per purchase in this category and period, the earliest first.
    """

    entry: LedgerEntry
    amount: Decimal
    count_days: tuple[date, ...]


def _spending_parts(
    entries: Iterable[LedgerEntry], period: Period
) -> Iterator[tuple[LedgerEntry, EntryPart]]:
    """Yield the parts of all entries that count as spending in the period.

    The only definition of what counts, so that totals and their transactions agree.
    """
    for entry in entries:
        if entry.kind in SPENDING_KINDS:
            for part in entry.parts:
                if period.contains(part.booking_date):
                    yield entry, part


def contributions(
    entries: Iterable[LedgerEntry], period: Period, category_id: str | None
) -> list[Contribution]:
    """Return the transactions that make up the spending of one category, the newest
    first. None stands for unassigned. Subcategories are not included.

    Each transaction appears once, also a refund of several purchases in the category.
    """
    parts: dict[str, tuple[LedgerEntry, list[EntryPart]]] = {}
    for entry, part in _spending_parts(entries, period):
        if part.category_id == category_id:
            parts.setdefault(entry.transaction.id, (entry, []))[1].append(part)
    result = [
        Contribution(
            entry,
            -sum((part.own_amount for part in entry_parts), Decimal(0)),
            tuple(sorted(part.booking_date for part in entry_parts)),
        )
        for entry, entry_parts in parts.values()
    ]
    return sorted(
        result,
        key=lambda c: (c.count_days[-1], c.entry.transaction.details.booking_date),
        reverse=True,
    )


def spending_by_category(
    entries: Iterable[LedgerEntry], period: Period
) -> dict[str | None, Decimal]:
    """Return the own spending per category ID, with None for unassigned.

    A refund reduces the category of each of its purchases by its part, in the
    month of that purchase (ANA-5).
    """
    spending: defaultdict[str | None, Decimal] = defaultdict(Decimal)
    for _, part in _spending_parts(entries, period):
        spending[part.category_id] -= part.own_amount
    return dict(spending)


def income_total(entries: Iterable[LedgerEntry], period: Period) -> Decimal:
    """Return the own income in the period (ANA-7)."""
    return sum(
        (
            entry.own_amount
            for entry in entries
            if entry.kind in INCOME_KINDS
            and period.contains(entry.transaction.details.booking_date)
        ),
        Decimal(0),
    )


def spending_by_main(
    spending: dict[str | None, Decimal], categories: Iterable[Category]
) -> list[MainSpending]:
    """Add the spending of subcategories to their main category."""
    result = []
    for branch in category_tree(categories):
        parts = tuple(
            PartSpending(category, spending[category.id])
            for category in (branch.main, *branch.subcategories)
            if category.id in spending
        )
        if parts:
            total = sum((part.amount for part in parts), Decimal(0))
            result.append(MainSpending(branch.main, total, parts))
    if None in spending:
        result.append(MainSpending(None, spending[None], ()))
    return result
