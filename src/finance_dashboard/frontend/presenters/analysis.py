"""What the analysis shows: shares of spending, what the chart leaves out, and the
transactions that make up the spending of a category."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from finance_dashboard.backend.domain.analysis import (
    Contribution,
    MainSpending,
    Period,
)
from finance_dashboard.backend.domain.ledger import EntryKind, LedgerEntry
from finance_dashboard.frontend.design.formatting import format_amount, format_month
from finance_dashboard.frontend.presenters.categories import UNASSIGNED_NAME
from finance_dashboard.frontend.presenters.columns import CategoryMark, Column
from finance_dashboard.frontend.presenters.formatting import format_date
from finance_dashboard.frontend.presenters.transactions import kind_name


@dataclass(frozen=True)
class PartRow:
    """A subcategory, or the main category itself for "Ohne Unterkategorie"."""

    name: str
    amount: Decimal
    category_id: str


@dataclass(frozen=True)
class Share:
    """Spending of a main category. The key is its ID, or None for unassigned.

    The parts are what the main category consists of, the largest first.
    """

    key: str | None
    name: str
    amount: Decimal
    color_slot: int | None
    parts: tuple[PartRow, ...] = ()


@dataclass(frozen=True)
class SpendingOverview:
    """Positive shares are drawn in the chart. The others are listed beside it (ANA-5)."""

    shares: list[Share]
    not_drawn: list[Share]
    total: Decimal


@dataclass(frozen=True)
class ContributionRow:
    """A transaction that counts in a category (ANA-3, ANA-5)."""

    contribution: Contribution

    @property
    def id(self) -> str:
        return self.entry.transaction.id

    @property
    def entry(self) -> LedgerEntry:
        return self.contribution.entry


SHARE_COLUMNS: tuple[Column[Share], ...] = (
    Column(
        "Kategorie",
        lambda share: share.name,
        220,
        mark=lambda share: CategoryMark(share.color_slot),
    ),
    Column(
        "Ausgaben",
        lambda share: format_amount(share.amount),
        130,
        sort_key=lambda share: share.amount,
        is_right_aligned=True,
    ),
)

PART_COLUMNS: tuple[Column[PartRow], ...] = (
    Column("Teil", lambda row: row.name, 260),
    Column(
        "Ausgaben",
        lambda row: format_amount(row.amount),
        130,
        sort_key=lambda row: row.amount,
        is_right_aligned=True,
    ),
)


CONTRIBUTION_COLUMNS: tuple[Column[ContributionRow], ...] = (
    Column(
        "Buchungstag",
        lambda row: format_date(row.entry.transaction.details.booking_date),
        115,
        sort_key=lambda row: row.entry.transaction.details.booking_date,
    ),
    Column("Name", lambda row: row.entry.transaction.details.counterparty, 170),
    Column(
        "Verwendungszweck",
        lambda row: " ".join(row.entry.transaction.details.purpose.split()),
        180,
    ),
    Column("Art", lambda row: contribution_kind(row.contribution), 250),
    Column(
        "Betrag",
        lambda row: format_amount(row.entry.transaction.details.amount, show_plus=True),
        110,
        sort_key=lambda row: row.entry.transaction.details.amount,
        is_right_aligned=True,
    ),
    Column(
        "Zählt",
        lambda row: format_amount(row.contribution.amount),
        110,
        sort_key=lambda row: row.contribution.amount,
        is_right_aligned=True,
    ),
)


def contribution_kind(contribution: Contribution) -> str:
    """Name the kind, and for a refund the purchases it counts for if they were not
    on the day of the refund."""
    entry = contribution.entry
    name = kind_name(entry)
    days = contribution.count_days
    if entry.kind is not EntryKind.REFUND or days == (
        entry.transaction.details.booking_date,
    ):
        return name
    if len(days) == 1:
        return f"{name} für Kauf vom {format_date(days[0])}"
    return f"{name} für {len(days)} Käufe"


def contribution_rows(contributions: Iterable[Contribution]) -> list[ContributionRow]:
    return [ContributionRow(contribution) for contribution in contributions]


def contribution_title(name: str, period: Period, total: Decimal) -> str:
    return f"{name} im Zeitraum {period_name(period)}: {format_amount(total)}"


def create_overview(spending: Iterable[MainSpending]) -> SpendingOverview:
    shares = sorted(
        (_share(main_spending) for main_spending in spending),
        key=lambda share: share.amount,
        reverse=True,
    )
    return SpendingOverview(
        shares=[share for share in shares if share.amount > 0],
        not_drawn=[share for share in shares if share.amount <= 0],
        total=sum((share.amount for share in shares), Decimal(0)),
    )


def part_rows(spending: MainSpending) -> list[PartRow]:
    """Return what a main category consists of, the largest part first."""
    rows = [
        PartRow(
            (
                "Ohne Unterkategorie"
                if part.category == spending.main
                else part.category.name
            ),
            part.amount,
            part.category.id,
        )
        for part in spending.parts
    ]
    return sorted(rows, key=lambda row: row.amount, reverse=True)


def period_name(period: Period) -> str:
    if period.month is None:
        return str(period.year)
    return format_month(date(period.year, period.month, 1))


def _share(spending: MainSpending) -> Share:
    if spending.main is None:
        return Share(None, UNASSIGNED_NAME, spending.amount, None)
    main = spending.main
    return Share(
        main.id, main.name, spending.amount, main.color_slot, tuple(part_rows(spending))
    )
