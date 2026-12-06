"""Rows and columns of the dialogs that link a refund to its purchases or a deduction
to its incomes."""

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal

from finance_dashboard.backend.domain.categories import Category
from finance_dashboard.backend.domain.deductions import IncomeCandidate
from finance_dashboard.backend.domain.ledger import LedgerEntry
from finance_dashboard.backend.domain.refunds import PurchaseCandidate
from finance_dashboard.frontend.design.formatting import format_amount
from finance_dashboard.frontend.presenters.categories import category_choices
from finance_dashboard.frontend.presenters.columns import CategoryMark, Column
from finance_dashboard.frontend.presenters.formatting import format_date
from finance_dashboard.frontend.presenters.transactions import describe_category

type Candidate = PurchaseCandidate | IncomeCandidate


@dataclass(frozen=True)
class CandidateRow:
    candidate: Candidate
    category_name: str
    mark: CategoryMark | None

    @property
    def id(self) -> str:
        return self.candidate.entry.transaction.id

    @property
    def entry(self) -> LedgerEntry:
        return self.candidate.entry

    @property
    def remaining(self) -> Decimal:
        return self.candidate.remaining


def create_candidate_rows(
    candidates: Iterable[Candidate], categories: Iterable[Category]
) -> list[CandidateRow]:
    """Name the category of each candidate as the transaction list does."""
    choices = {choice.id: choice for choice in category_choices(categories)}
    return [
        CandidateRow(candidate, *describe_category(candidate.entry, choices))
        for candidate in candidates
    ]


CANDIDATE_COLUMNS: tuple[Column[CandidateRow], ...] = (
    Column(
        "Buchungstag",
        lambda c: format_date(c.entry.transaction.details.booking_date),
        115,
        sort_key=lambda c: c.entry.transaction.details.booking_date,
    ),
    Column("Name", lambda c: c.entry.transaction.details.counterparty, 170),
    Column(
        "Verwendungszweck",
        lambda c: " ".join(c.entry.transaction.details.purpose.split()),
        200,
    ),
    Column("Kategorie", lambda c: c.category_name, 190, mark=lambda c: c.mark),
    Column(
        "Betrag",
        lambda c: format_amount(c.entry.transaction.details.amount),
        110,
        sort_key=lambda c: c.entry.transaction.details.amount,
        is_right_aligned=True,
    ),
    Column(
        "Noch offen",
        lambda c: format_amount(c.remaining),
        110,
        sort_key=lambda c: c.remaining,
        is_right_aligned=True,
    ),
)
