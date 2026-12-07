"""Analyses of own spending and own income (ANA)."""

from collections.abc import Collection
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from finance_dashboard.backend.application.ledger_service import LedgerService
from finance_dashboard.backend.application.ports import Repository
from finance_dashboard.backend.domain.analysis import (
    Contribution,
    MainTotal,
    Period,
    Side,
    by_main,
    contributions,
    income_total,
    totals_by_category,
)
from finance_dashboard.backend.domain.categories import Category


@dataclass(frozen=True)
class Analysis:
    """The totals of one side, and the spending and income totals to compare."""

    totals: list[MainTotal]
    spending: Decimal
    income: Decimal
    has_assignable_unassigned: bool
    """Whether a transaction counts as unassigned that can take a category, and not
    only deductions whose income is gone."""


class AnalysisService:
    def __init__(self, ledger: LedgerService, categories: Repository[Category]) -> None:
        self._ledger = ledger
        self._categories = categories

    def totals(
        self,
        period: Period,
        account_ids: Collection[str] | None = None,
        side: Side = Side.SPENDING,
    ) -> list[MainTotal]:
        """Return the own spending or income per main category in the given
        accounts (ANA-1, ANA-9)."""
        totals = totals_by_category(self._ledger.entries(account_ids), period, side)
        return by_main(totals, self._categories.load())

    def analysis(
        self,
        period: Period,
        account_ids: Collection[str] | None = None,
        side: Side = Side.SPENDING,
    ) -> Analysis:
        """Return the totals of the side and both overall totals, from one reading
        of the ledger (ANA-7)."""
        entries = self._ledger.entries(account_ids)
        totals = totals_by_category(entries, period, side)
        spending = (
            totals
            if side is Side.SPENDING
            else totals_by_category(entries, period, Side.SPENDING)
        )
        unassigned = contributions(entries, period, None, side)
        return Analysis(
            by_main(totals, self._categories.load()),
            sum(spending.values(), Decimal(0)),
            income_total(entries, period),
            any(c.entry.is_unassigned for c in unassigned),
        )

    def contributions(
        self,
        period: Period,
        category_id: str | None,
        account_ids: Collection[str] | None = None,
        side: Side = Side.SPENDING,
    ) -> list[Contribution]:
        """Return the transactions that make up the total of one category, without
        its subcategories. None stands for unassigned."""
        entries = self._ledger.entries(account_ids)
        return contributions(entries, period, category_id, side)

    def income(
        self, period: Period, account_ids: Collection[str] | None = None
    ) -> Decimal:
        """Return the own income in the given accounts (ANA-1, ANA-7)."""
        return income_total(self._ledger.entries(account_ids), period)

    def latest_date(self) -> date | None:
        """Return the latest day on which a transaction counts, to start the analysis
        there. Settlement dates can be later than all booking dates (TRA-5)."""
        dates = [part.count_date for e in self._ledger.entries() for part in e.parts]
        return max(dates, default=None)
