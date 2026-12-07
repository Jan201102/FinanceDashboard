import pytest
from fakes import InMemoryRepository, transaction

from finance_dashboard.backend.application.categorization_service import (
    CategorizationService,
)
from finance_dashboard.backend.application.errors import InvalidInputError
from finance_dashboard.backend.application.ledger_service import LedgerService
from finance_dashboard.backend.application.settings import Setting, Settings
from finance_dashboard.backend.domain.categories import Assignment, Category
from finance_dashboard.backend.domain.transfers import TransferCorrection


class SamePurpose:
    """Suggests the category of the last example with the same purpose."""

    def __init__(self, id_):
        self.id = self.name = id_
        self.examples = None

    def train(self, examples):
        self.examples = {e.transaction.id: e.category_id for e in examples}
        self._categories = {
            e.transaction.details.purpose: e.category_id for e in examples
        }
        return self

    def suggest(self, transaction):
        return self._categories.get(transaction.details.purpose)


class Setup:
    def __init__(self):
        self.transactions = InMemoryRepository(
            transaction("shop1", purpose="Laden"),
            transaction("shop2", purpose="Laden"),
            transaction("shop3", purpose="Laden"),
            transaction("rent", purpose="Miete"),
        )
        self.assignments = InMemoryRepository()
        self.corrections = InMemoryRepository()
        self.settings = InMemoryRepository()
        self.algorithms = [SamePurpose("first"), SamePurpose("second")]
        categories = InMemoryRepository(
            Category("living", "Lebenshaltung"), Category("home", "Wohnen")
        )
        self.ledger = LedgerService(
            InMemoryRepository(),
            self.transactions,
            self.corrections,
            categories,
            self.assignments,
            InMemoryRepository(),
            InMemoryRepository(),
            InMemoryRepository(),
            InMemoryRepository(),
            InMemoryRepository(),
        )
        self.service = CategorizationService(
            self.algorithms,
            self.ledger,
            categories,
            self.assignments,
            Settings(self.settings),
        )

    @property
    def categories(self):
        return {
            entry.transaction.id: entry.category_id
            for entry in self.ledger.entries()
            if entry.category_id is not None
        }


@pytest.fixture
def setup():
    return Setup()


def test_learns_from_the_user_and_fills_unassigned_transactions(setup):
    setup.service.set_category({"shop1"}, "living")
    assert setup.categories == {
        "shop1": "living",
        "shop2": "living",
        "shop3": "living",
    }
    # Only the category set by hand is an example, not the suggested ones.
    setup.service.categorize_unassigned()
    assert setup.algorithms[0].examples == {"shop1": "living"}


def test_never_changes_an_existing_category(setup):
    setup.service.set_category({"shop1"}, "living")
    setup.service.set_category({"shop2"}, "home")
    setup.service.categorize_unassigned()
    assert setup.categories == {"shop1": "living", "shop2": "home", "shop3": "living"}


def test_category_cleared_by_hand_stays_empty(setup):
    setup.service.set_category({"shop1"}, "living")
    setup.service.set_category({"shop2"}, None)
    setup.service.categorize_unassigned()
    assert setup.categories == {"shop1": "living", "shop3": "living"}


def test_ignores_transfers(setup):
    setup.corrections.save([TransferCorrection("shop2", True)])
    setup.service.set_category({"shop1"}, "living")
    assert "shop2" not in {a.transaction_id for a in setup.assignments.items}


def test_rejects_unknown_category(setup):
    with pytest.raises(InvalidInputError):
        setup.service.set_category({"shop1"}, "deleted")
    assert setup.assignments.items == ()


def test_chosen_algorithm_learns_from_all_categories_set_by_hand(setup):
    setup.assignments.save([Assignment("shop1", "living", True)])
    assert setup.service.active_algorithm().id == "first"
    setup.service.choose_algorithm("second")
    assert setup.service.active_algorithm().id == "second"
    assert setup.algorithms[1].examples == {"shop1": "living"}
    assert setup.categories["shop2"] == "living"


def test_removed_algorithm_is_replaced_by_the_first(setup):
    setup.settings.save([Setting("categorization_algorithm", "removed")])
    assert setup.service.active_algorithm().id == "first"
