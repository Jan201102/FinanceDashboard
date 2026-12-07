"""Reuses the category that the user gave the same counterparty before.

It needs several examples that all agree, so one example does not decide for all others.
Payments through a card processor share its name. They get a category as long as all
examples agree, even if the shops differ.
"""

from collections import defaultdict
from collections.abc import Sequence

from finance_dashboard.backend.domain.accounts import normalize_iban
from finance_dashboard.backend.domain.transactions import (
    LabeledTransaction,
    Transaction,
)

MIN_EXAMPLES = 2


class KnownCounterparty:
    id = "known_counterparty"
    name = "Bekannte Empfänger"

    def train(self, examples: Sequence[LabeledTransaction]) -> "CounterpartyCategories":
        categories = defaultdict(list)
        for example in examples:
            for key in _keys(example.transaction):
                categories[key].append(example.category_id)
        return CounterpartyCategories(categories)


class CounterpartyCategories:
    def __init__(self, categories: dict[str, list[str]]) -> None:
        self._categories = categories

    def suggest(self, transaction: Transaction) -> str | None:
        """Use the most specific key that has enough examples."""
        for key in _keys(transaction):
            categories = self._categories.get(key, [])
            if len(categories) >= MIN_EXAMPLES:
                return categories[0] if len(set(categories)) == 1 else None
        return None


def _keys(transaction: Transaction) -> list[str]:
    """Return what identifies the counterparty, the most specific first."""
    details = transaction.details
    keys = {
        "creditor": details.creditor_id,
        "iban": normalize_iban(details.counterparty_iban),
        "name": " ".join(details.counterparty.casefold().split()),
    }
    return [f"{kind}:{value}" for kind, value in keys.items() if value]


ALGORITHM = KnownCounterparty()
