"""Own spending or own income per category in a month, a quarter or a year (ANA-2 to
ANA-9)."""

from collections import defaultdict
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import Enum

from finance_dashboard.backend.domain.categories import Category, category_tree
from finance_dashboard.backend.domain.ledger import EntryKind, EntryPart, LedgerEntry

# Income and transfers are no spending. Refunds reduce it (ANA-4, ANA-5).
SPENDING_KINDS = (EntryKind.EXPENSE, EntryKind.REFUND)
# Deductions reduce the income (ANA-7, ANA-8).
INCOME_KINDS = (EntryKind.INCOME, EntryKind.DEDUCTION)


class Side(Enum):
    """What an analysis adds up: own spending or own income (ANA-9).

    The sign turns own amounts into positive totals.
    """

    SPENDING = (SPENDING_KINDS, Decimal(-1))
    INCOME = (INCOME_KINDS, Decimal(1))

    @property
    def kinds(self) -> tuple[EntryKind, ...]:
        return self.value[0]

    @property
    def sign(self) -> Decimal:
        return self.value[1]


class Unit(Enum):
    """How long a period is (ANA-2)."""

    MONTH = 1
    QUARTER = 3
    YEAR = 12


@dataclass(frozen=True)
class Period:
    """A month, a quarter (1 to 4) if only that is given, or else a whole year."""

    year: int
    month: int | None = None
    quarter: int | None = None

    def __post_init__(self) -> None:
        if self.month is not None and self.quarter is not None:
            raise ValueError("A period is either a month or a quarter.")
        if self.month is not None and not 1 <= self.month <= 12:
            raise ValueError(f"Invalid month: {self.month}")
        if self.quarter is not None and not 1 <= self.quarter <= 4:
            raise ValueError(f"Invalid quarter: {self.quarter}")

    @classmethod
    def containing(cls, day: date, unit: Unit = Unit.MONTH) -> "Period":
        if unit is Unit.MONTH:
            return cls(day.year, day.month)
        if unit is Unit.QUARTER:
            return cls(day.year, quarter=quarter_of(day.month))
        return cls(day.year)

    @property
    def unit(self) -> Unit:
        if self.month is not None:
            return Unit.MONTH
        return Unit.YEAR if self.quarter is None else Unit.QUARTER

    @property
    def first_month(self) -> int:
        if self.month is not None:
            return self.month
        return 1 if self.quarter is None else 3 * self.quarter - 2

    def contains(self, day: date) -> bool:
        first = self.first_month
        return day.year == self.year and first <= day.month < first + self.unit.value

    def previous(self) -> "Period":
        return self._moved(-1)

    def next(self) -> "Period":
        return self._moved(1)

    def _moved(self, step: int) -> "Period":
        months = self.unit.value
        years, index = divmod(self.first_month - 1 + step * months, 12)
        return Period.containing(date(self.year + years, index + 1, 1), self.unit)


def quarter_of(month: int) -> int:
    return (month - 1) // 3 + 1


@dataclass(frozen=True)
class PartTotal:
    """Spending or income of a subcategory, or of the main category itself."""

    category: Category
    amount: Decimal


@dataclass(frozen=True)
class MainTotal:
    """Own spending or income of a main category with its parts, or of unassigned
    for None.

    The amounts can be zero or negative if refunds outweigh the spending, or
    deductions the income.
    """

    main: Category | None
    amount: Decimal
    parts: tuple[PartTotal, ...]


@dataclass(frozen=True)
class Contribution:
    """What one transaction adds to the spending or income of a category in a
    period.

    The amount is positive for an expense or income, negative for the parts of a
    refund or deduction. A refund counts on the days of its purchases (ANA-5), so it
    has one day per purchase in this category and period, the earliest first.
    """

    entry: LedgerEntry
    amount: Decimal
    count_days: tuple[date, ...]


def _parts(
    entries: Iterable[LedgerEntry], period: Period, side: Side
) -> Iterator[tuple[LedgerEntry, EntryPart]]:
    """Yield the parts of all entries that count for the side in the period.

    The only definition of what counts, so that totals and their transactions agree.
    """
    for entry in entries:
        if entry.kind in side.kinds:
            for part in entry.parts:
                if period.contains(part.count_date):
                    yield entry, part


def contributions(
    entries: Iterable[LedgerEntry],
    period: Period,
    category_id: str | None,
    side: Side = Side.SPENDING,
) -> list[Contribution]:
    """Return the transactions that make up the total of one category, the newest
    first. None stands for unassigned. Subcategories are not included.

    Each transaction appears once, also a refund of several purchases or a deduction
    of several incomes in the category.
    """
    parts: dict[str, tuple[LedgerEntry, list[EntryPart]]] = {}
    for entry, part in _parts(entries, period, side):
        if part.category_id == category_id:
            parts.setdefault(entry.transaction.id, (entry, []))[1].append(part)
    result = [
        Contribution(
            entry,
            side.sign * sum((part.own_amount for part in entry_parts), Decimal(0)),
            tuple(sorted(part.count_date for part in entry_parts)),
        )
        for entry, entry_parts in parts.values()
    ]
    return sorted(
        result,
        key=lambda c: (c.count_days[-1], c.entry.transaction.details.booking_date),
        reverse=True,
    )


def totals_by_category(
    entries: Iterable[LedgerEntry], period: Period, side: Side
) -> dict[str | None, Decimal]:
    """Return the own spending or income per category ID, with None for unassigned.

    A refund reduces the category of each of its purchases by its part, in the
    month of that purchase (ANA-5). A deduction reduces the category of each of its
    incomes by its part (ANA-9).
    """
    totals: defaultdict[str | None, Decimal] = defaultdict(Decimal)
    for _, part in _parts(entries, period, side):
        totals[part.category_id] += side.sign * part.own_amount
    return dict(totals)


def spending_by_category(
    entries: Iterable[LedgerEntry], period: Period
) -> dict[str | None, Decimal]:
    """Return the own spending per category ID, with None for unassigned."""
    return totals_by_category(entries, period, Side.SPENDING)


def income_total(entries: Iterable[LedgerEntry], period: Period) -> Decimal:
    """Return the own income in the period (ANA-7), the sum of all categories."""
    parts = _parts(entries, period, Side.INCOME)
    return sum((part.own_amount for _, part in parts), Decimal(0))


def by_main(
    totals: dict[str | None, Decimal], categories: Iterable[Category]
) -> list[MainTotal]:
    """Add the totals of subcategories to their main category."""
    result = []
    for branch in category_tree(categories):
        parts = tuple(
            PartTotal(category, totals[category.id])
            for category in (branch.main, *branch.subcategories)
            if category.id in totals
        )
        if parts:
            total = sum((part.amount for part in parts), Decimal(0))
            result.append(MainTotal(branch.main, total, parts))
    if None in totals:
        result.append(MainTotal(None, totals[None], ()))
    return result
