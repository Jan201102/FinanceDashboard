"""Envelope budgets (ENV)."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from decimal import Decimal

from finance_dashboard.backend.domain.categories import Category, category_tree


@dataclass(frozen=True)
class Envelope:
    """A monthly budget for some categories. Unspent money does not roll over (ENV-5)."""

    id: str
    name: str
    budget: Decimal


@dataclass(frozen=True)
class EnvelopeCategory:
    """A category that belongs to an envelope, at most one per category (ENV-2).

    A subcategory without an envelope of its own belongs to that of its main category.
    """

    envelope_id: str
    category_id: str


@dataclass(frozen=True)
class EnvelopeAccount:
    """An account whose spending counts towards the envelopes (ENV-3)."""

    account_id: str


@dataclass(frozen=True)
class EnvelopeStatus:
    """Budget, own spending and what is left of an envelope in one month (ENV-4).

    The remaining amount is negative if the envelope is overspent.
    """

    envelope: Envelope
    spent: Decimal

    @property
    def remaining(self) -> Decimal:
        return self.envelope.budget - self.spent


def envelopes_by_category(
    links: Iterable[EnvelopeCategory], categories: Iterable[Category]
) -> dict[str, str]:
    """Return the envelope ID of every category that belongs to one."""
    own = {link.category_id: link.envelope_id for link in links}
    result = {}
    for branch in category_tree(categories):
        main_envelope = own.get(branch.main.id)
        if main_envelope:
            result[branch.main.id] = main_envelope
        for sub in branch.subcategories:
            if envelope_id := own.get(sub.id, main_envelope):
                result[sub.id] = envelope_id
    return result


def envelope_status(
    envelopes: Iterable[Envelope],
    envelope_by_category: Mapping[str, str],
    spending: Mapping[str | None, Decimal],
) -> list[EnvelopeStatus]:
    """Add up the spending of the categories of each envelope.

    The spending is by category ID, as analysis.spending_by_category returns it.
    """
    spent = {envelope.id: Decimal(0) for envelope in envelopes}
    for category_id, amount in spending.items():
        envelope_id = envelope_by_category.get(category_id) if category_id else None
        if envelope_id in spent:
            spent[envelope_id] += amount
    return [EnvelopeStatus(envelope, spent[envelope.id]) for envelope in envelopes]
