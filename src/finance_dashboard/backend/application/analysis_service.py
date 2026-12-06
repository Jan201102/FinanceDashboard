"""Analyses of own spending (ANA)."""

from collections.abc import Collection
from datetime import date
from decimal import Decimal

from finance_dashboard.backend.application.ledger_service import LedgerService
from finance_dashboard.backend.application.ports import Repository
from finance_dashboard.backend.domain.analysis import (
    Contribution,
    MainSpending,
    Period,
    contributions,
    income_total,
    spending_by_category,
    spending_by_main,
)
from finance_dashboard.backend.domain.categories import Category


class AnalysisService:
    def __init__(self, ledger: LedgerService, categories: Repository[Category]) -> None:
        self._ledger = ledger
        self._categories = categories

    def spending(
        self, period: Period, account_ids: Collection[str] | None = None
    ) -> list[MainSpending]:
        """Return the own spending per main category in the given accounts (ANA-1)."""
        spending = spending_by_category(self._ledger.entries(account_ids), period)
        return spending_by_main(spending, self._categories.load())

    def contributions(
        self,
        period: Period,
        category_id: str | None,
        account_ids: Collection[str] | None = None,
    ) -> list[Contribution]:
        """Return the transactions that make up the spending of one category, without
        its subcategories. None stands for unassigned."""
        return contributions(self._ledger.entries(account_ids), period, category_id)

    def income(
        self, period: Period, account_ids: Collection[str] | None = None
    ) -> Decimal:
        """Return the own income in the given accounts (ANA-1, ANA-7)."""
        return income_total(self._ledger.entries(account_ids), period)

    def latest_booking_date(self) -> date | None:
        """Return the date of the newest transaction, to start the analysis there."""
        dates = [e.transaction.details.booking_date for e in self._ledger.entries()]
        return max(dates, default=None)
