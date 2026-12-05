"""What the analysis shows: shares of spending, and what the chart leaves out."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from finance_dashboard.backend.domain.analysis import MainSpending, Period
from finance_dashboard.frontend.design.formatting import format_amount, format_month
from finance_dashboard.frontend.presenters.categories import UNASSIGNED_NAME
from finance_dashboard.frontend.presenters.columns import CategoryMark, Column


@dataclass(frozen=True)
class Share:
    """Spending of a main category. The key is its ID, or None for unassigned."""

    key: str | None
    name: str
    amount: Decimal
    color_slot: int | None


@dataclass(frozen=True)
class SpendingOverview:
    """Positive shares are drawn in the chart. The others are listed beside it (ANA-5)."""

    shares: list[Share]
    not_drawn: list[Share]
    total: Decimal


@dataclass(frozen=True)
class PartRow:
    name: str
    amount: Decimal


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
    return Share(main.id, main.name, spending.amount, main.color_slot)
