"""Envelope budgets (ENV)."""

from collections.abc import Collection, Iterable
from dataclasses import dataclass
from decimal import Decimal
from uuid import uuid4

from finance_dashboard.backend.application.errors import InvalidInputError
from finance_dashboard.backend.application.ledger_service import LedgerService
from finance_dashboard.backend.application.ports import Repository
from finance_dashboard.backend.domain.accounts import Account
from finance_dashboard.backend.domain.analysis import Period, spending_by_category
from finance_dashboard.backend.domain.categories import Category
from finance_dashboard.backend.domain.envelopes import (
    Envelope,
    EnvelopeAccount,
    EnvelopeCategory,
    EnvelopeStatus,
    envelope_status,
    envelopes_by_category,
)

CENT = Decimal("0.01")
# Larger amounts are surely typing errors, and Decimal cannot round them to cents.
MAX_BUDGET = Decimal("1000000")


@dataclass(frozen=True)
class EnvelopeDetails:
    """An envelope with the categories chosen for it."""

    envelope: Envelope
    category_ids: frozenset[str]


class EnvelopeService:
    def __init__(
        self,
        ledger: LedgerService,
        accounts: Repository[Account],
        categories: Repository[Category],
        envelopes: Repository[Envelope],
        envelope_categories: Repository[EnvelopeCategory],
        envelope_accounts: Repository[EnvelopeAccount],
    ) -> None:
        self._ledger = ledger
        self._accounts = accounts
        self._categories = categories
        self._envelopes = envelopes
        self._envelope_categories = envelope_categories
        self._envelope_accounts = envelope_accounts

    def envelopes(self) -> list[EnvelopeDetails]:
        links = self._envelope_categories.load()
        return [
            EnvelopeDetails(
                envelope,
                frozenset(
                    link.category_id
                    for link in links
                    if link.envelope_id == envelope.id
                ),
            )
            for envelope in self._envelopes.load()
        ]

    def new_id(self) -> str:
        """Return the ID for an envelope that is about to be created."""
        return uuid4().hex

    def create(
        self,
        envelope_id: str,
        name: str,
        budget: Decimal,
        category_ids: Collection[str],
    ) -> None:
        """Create an envelope with an ID from new_id().

        If an earlier attempt with the same ID was interrupted, it is completed.
        Raise InvalidInputError with the field name, budget or categories.
        """
        self._save(Envelope(envelope_id, name, budget), category_ids)

    def update(
        self,
        envelope_id: str,
        name: str,
        budget: Decimal,
        category_ids: Collection[str],
    ) -> None:
        """Change an envelope, or raise InvalidInputError as create() does."""
        if all(envelope.id != envelope_id for envelope in self._envelopes.load()):
            raise InvalidInputError("Den Umschlag gibt es nicht mehr.")
        self._save(Envelope(envelope_id, name, budget), category_ids)

    def delete(self, envelope_id: str) -> None:
        # Links go first, so an interruption never leaves links without a target.
        self._envelope_categories.save(
            link
            for link in self._envelope_categories.load()
            if link.envelope_id != envelope_id
        )
        self._envelopes.save(e for e in self._envelopes.load() if e.id != envelope_id)

    def envelopes_counting(self, category_ids: Collection[str]) -> list[str]:
        """Return the names of the envelopes that count any of these categories.

        A subcategory without an envelope of its own counts for that of its main.
        """
        envelope_ids = envelopes_by_category(
            self._envelope_categories.load(), self._categories.load()
        )
        counting = {envelope_ids[id_] for id_ in category_ids if id_ in envelope_ids}
        return [e.name for e in self._envelopes.load() if e.id in counting]

    def account_ids(self) -> set[str] | None:
        """Return the accounts that count towards the envelopes, or None for all."""
        existing = {account.id for account in self._accounts.load()}
        # Deleted accounts are ignored. If none is left, all accounts count.
        chosen = {a.account_id for a in self._envelope_accounts.load()} & existing
        return chosen or None

    def choose_accounts(self, account_ids: Collection[str] | None) -> None:
        """Choose the accounts that count, independent of the analyses (ENV-3)."""
        self._envelope_accounts.save(EnvelopeAccount(id_) for id_ in account_ids or ())

    def month(self, year: int, month: int) -> list[EnvelopeStatus]:
        """Return budget, own spending and what is left of each envelope (ENV-4)."""
        categories = self._categories.load()
        entries = self._ledger.entries(self.account_ids())
        spending = spending_by_category(entries, Period(year, month))
        envelope_by_category = envelopes_by_category(
            self._envelope_categories.load(), categories
        )
        return envelope_status(self._envelopes.load(), envelope_by_category, spending)

    def _save(self, envelope: Envelope, category_ids: Collection[str]) -> None:
        envelopes = self._envelopes.load()
        links = self._envelope_categories.load()
        envelope = _validated(envelope, envelopes)
        _check_categories(envelope, category_ids, links, self._categories.load())

        others = [link for link in links if link.envelope_id != envelope.id]
        new_links = [EnvelopeCategory(envelope.id, id_) for id_ in category_ids]
        exists = any(e.id == envelope.id for e in envelopes)
        saved = [envelope if e.id == envelope.id else e for e in envelopes]
        # The envelope goes first, so an interruption never leaves links without it.
        self._envelopes.save(saved if exists else [*envelopes, envelope])
        self._envelope_categories.save([*others, *new_links])


def _validated(envelope: Envelope, envelopes: Iterable[Envelope]) -> Envelope:
    name = envelope.name.strip()
    if not name:
        raise InvalidInputError("Gib einen Namen für den Umschlag ein.", field="name")
    for other in envelopes:
        if other.id != envelope.id and other.name.casefold() == name.casefold():
            raise InvalidInputError(
                f"Den Umschlag „{other.name}“ gibt es bereits.", field="name"
            )
    if not 0 < envelope.budget < MAX_BUDGET:
        raise InvalidInputError(
            "Gib ein monatliches Budget zwischen 0 und 1.000.000 € ein.",
            field="budget",
        )
    if envelope.budget != envelope.budget.quantize(CENT):
        raise InvalidInputError("Gib das Budget in ganzen Cent an.", field="budget")
    return Envelope(envelope.id, name, envelope.budget)


def _check_categories(
    envelope: Envelope,
    category_ids: Collection[str],
    links: Iterable[EnvelopeCategory],
    categories: Iterable[Category],
) -> None:
    """Each category may belong to one envelope only (ENV-2)."""
    names = {category.id: category.name for category in categories}
    if not category_ids:
        raise InvalidInputError("Wähle mindestens eine Kategorie.", field="categories")
    for category_id in category_ids:
        if category_id not in names:
            raise InvalidInputError(
                "Eine der Kategorien gibt es nicht mehr.", field="categories"
            )
    for link in links:
        if link.envelope_id != envelope.id and link.category_id in category_ids:
            raise InvalidInputError(
                f"„{names[link.category_id]}“ gehört schon zu einem anderen Umschlag.",
                field="categories",
            )
