"""What the envelope view and its dialog show."""

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal

from finance_dashboard.backend.application.envelope_service import EnvelopeDetails
from finance_dashboard.backend.domain.categories import Category
from finance_dashboard.backend.domain.envelopes import EnvelopeStatus
from finance_dashboard.frontend.presenters.categories import category_choices


@dataclass(frozen=True)
class MonthTotals:
    """Overspending in one envelope is not balanced with what is left in another."""

    budget: Decimal
    spent: Decimal
    left: Decimal
    overspent: Decimal


@dataclass(frozen=True)
class CategoryOption:
    """A category in the dialog. It cannot be chosen if another envelope has it."""

    id: str
    name: str
    is_subcategory: bool
    color_slot: int | None
    other_envelope: str | None


def month_totals(statuses: Iterable[EnvelopeStatus]) -> MonthTotals:
    statuses = list(statuses)
    return MonthTotals(
        budget=sum((s.envelope.budget for s in statuses), Decimal(0)),
        spent=sum((s.spent for s in statuses), Decimal(0)),
        left=sum((s.remaining for s in statuses if s.remaining > 0), Decimal(0)),
        overspent=sum((-s.remaining for s in statuses if s.remaining < 0), Decimal(0)),
    )


def category_options(
    categories: Iterable[Category],
    envelopes: Iterable[EnvelopeDetails],
    edited_id: str | None,
) -> list[CategoryOption]:
    """Return all categories in the displayed order (ENV-2)."""
    owners = {
        category_id: details.envelope.name
        for details in envelopes
        if details.envelope.id != edited_id
        for category_id in details.category_ids
    }
    return [
        CategoryOption(
            choice.id,
            choice.name,
            choice.is_subcategory,
            choice.color_slot,
            owners.get(choice.id),
        )
        for choice in category_choices(categories)
    ]


def format_budget(amount: Decimal) -> str:
    """Return a budget as it is entered, e.g. 1.234,50."""
    return f"{amount:,.2f}".translate(str.maketrans(",.", ".,"))
