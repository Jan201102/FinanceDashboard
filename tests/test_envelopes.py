from decimal import Decimal

import pytest
from fakes import InMemoryRepository, transaction

from finance_dashboard.backend.application.envelope_service import (
    EnvelopeDetails,
    EnvelopeService,
)
from finance_dashboard.backend.application.errors import InvalidInputError
from finance_dashboard.backend.application.ledger_service import LedgerService
from finance_dashboard.backend.application.ports import StorageError
from finance_dashboard.backend.domain.accounts import Account
from finance_dashboard.backend.domain.categories import Assignment, Category
from finance_dashboard.backend.domain.envelopes import (
    Envelope,
    EnvelopeAccount,
    EnvelopeCategory,
    envelopes_by_category,
)
from finance_dashboard.backend.domain.refunds import RefundPart
from finance_dashboard.composition import create_repositories, create_services

HOME = Category("home", "Wohnen", color_slot=0)
RENT = Category("rent", "Miete", "home")
POWER = Category("power", "Strom", "home")
FOOD = Category("food", "Lebenshaltung", color_slot=1)
FUN = Category("fun", "Konsum", color_slot=2)


def test_subcategory_belongs_to_the_envelope_of_its_main_unless_it_has_its_own():
    links = [EnvelopeCategory("living", "home"), EnvelopeCategory("energy", "power")]
    assert envelopes_by_category(links, [HOME, RENT, POWER, FOOD]) == {
        "home": "living",
        "rent": "living",
        "power": "energy",
    }


class Setup:
    def __init__(self):
        self.envelopes = InMemoryRepository()
        self.links = InMemoryRepository()
        self.chosen_accounts = InMemoryRepository()
        self.refunds = InMemoryRepository()
        accounts = InMemoryRepository(Account("giro", "Giro"), Account("card", "Karte"))
        categories = InMemoryRepository(HOME, RENT, POWER, FOOD, FUN)
        transactions = InMemoryRepository(
            transaction("rent", amount="-800.00", day=1),
            transaction("power", amount="-60.00", day=2),
            transaction("food", amount="-120.00", day=3),
            transaction("food-card", "card", amount="-30.00", day=4),
            transaction("food-back", "card", amount="20.00", day=5),
            transaction("fun", amount="-50.00", day=6),
            transaction("open", amount="-10.00", day=7),
            transaction("july", amount="-99.00", month=7),
        )
        assignments = InMemoryRepository(
            *(
                Assignment(id_, category_id, True)
                for id_, category_id in (
                    ("rent", "rent"),
                    ("power", "power"),
                    ("food", "food"),
                    ("food-card", "food"),
                    ("fun", "fun"),
                    ("july", "food"),
                )
            )
        )
        ledger = LedgerService(
            accounts,
            transactions,
            InMemoryRepository(),
            categories,
            assignments,
            self.refunds,
            InMemoryRepository(),
            InMemoryRepository(),
            InMemoryRepository(),
            InMemoryRepository(),
        )
        self.service = EnvelopeService(
            ledger,
            accounts,
            categories,
            self.envelopes,
            self.links,
            self.chosen_accounts,
        )

    def statuses(self):
        return {
            status.envelope.name: (status.spent, status.remaining)
            for status in self.service.month(2025, 8)
        }


@pytest.fixture
def setup():
    return Setup()


def test_month_shows_budget_spending_and_remaining(setup):
    setup.service.create(setup.service.new_id(), "Wohnen", Decimal("900"), {"home"})
    setup.service.create(setup.service.new_id(), "Essen", Decimal("100"), {"food"})
    setup.service.create(setup.service.new_id(), "Leer", Decimal("50"), {"fun"})
    setup.service.update(
        setup.envelopes.items[2].id, "Freizeit", Decimal("40"), {"fun"}
    )
    assert setup.statuses() == {
        "Wohnen": (Decimal("860.00"), Decimal("40.00")),
        "Essen": (Decimal("150.00"), Decimal("-50.00")),
        "Freizeit": (Decimal("50.00"), Decimal("-10.00")),
    }


def test_refund_counts_for_the_account_of_its_purchase(setup):
    setup.service.create(setup.service.new_id(), "Essen", Decimal("100"), {"food"})
    setup.refunds.save([RefundPart("food-back", "food", None)])
    setup.service.choose_accounts({"giro"})
    assert setup.statuses() == {"Essen": (Decimal("100.00"), Decimal("0.00"))}


def test_only_chosen_accounts_count(setup):
    setup.service.create(setup.service.new_id(), "Essen", Decimal("100"), {"food"})
    setup.service.choose_accounts({"card"})
    assert setup.service.account_ids() == {"card"}
    assert setup.statuses() == {"Essen": (Decimal("30.00"), Decimal("70.00"))}
    setup.service.choose_accounts(None)
    assert setup.service.account_ids() is None


def test_deleted_accounts_are_ignored(setup):
    setup.chosen_accounts.save([EnvelopeAccount("deleted")])
    assert setup.service.account_ids() is None


def test_category_belongs_to_one_envelope_only(setup):
    setup.service.create(setup.service.new_id(), "Wohnen", Decimal("900"), {"home"})
    with pytest.raises(InvalidInputError) as error:
        setup.service.create(setup.service.new_id(), "Miete", Decimal("800"), {"home"})
    assert error.value.field == "categories"
    setup.service.create(setup.service.new_id(), "Miete", Decimal("800"), {"rent"})
    assert len(setup.envelopes.items) == 2


@pytest.mark.parametrize(
    ("name", "budget", "category_ids", "field"),
    [
        (" ", "10", {"food"}, "name"),
        ("Neu", "0", {"fun"}, "budget"),
        ("Neu", "9" * 30, {"fun"}, "budget"),
        ("Neu", "10", set(), "categories"),
        ("Neu", "10", {"deleted"}, "categories"),
        ("ESSEN ", "10", {"fun"}, "name"),
    ],
)
def test_rejects_invalid_envelope(setup, name, budget, category_ids, field):
    setup.service.create(setup.service.new_id(), "Essen", Decimal("100"), {"food"})
    with pytest.raises(InvalidInputError) as error:
        setup.service.create(
            setup.service.new_id(), name, Decimal(budget), category_ids
        )
    assert error.value.field == field
    assert len(setup.envelopes.items) == 1


def test_delete_removes_envelope_and_its_links(setup):
    setup.service.create(setup.service.new_id(), "Essen", Decimal("100"), {"food"})
    setup.service.create(setup.service.new_id(), "Wohnen", Decimal("900"), {"home"})
    food, home = setup.service.envelopes()
    setup.service.delete(food.envelope.id)
    assert setup.service.envelopes() == [home]
    assert setup.links.items == (EnvelopeCategory(home.envelope.id, "home"),)
    assert home == EnvelopeDetails(
        Envelope(home.envelope.id, "Wohnen", Decimal("900")), frozenset({"home"})
    )


def test_interrupted_creation_can_be_completed(setup):
    envelope_id = setup.service.new_id()
    setup.links.fails_to_save = True
    with pytest.raises(StorageError):
        setup.service.create(envelope_id, "Essen", Decimal("100"), {"food"})
    setup.links.fails_to_save = False
    setup.service.create(envelope_id, "Essen", Decimal("100"), {"food"})
    (details,) = setup.service.envelopes()
    assert details.category_ids == {"food"}


def test_changing_a_deleted_envelope_is_rejected(setup):
    with pytest.raises(InvalidInputError):
        setup.service.update("deleted", "Essen", Decimal("100"), {"food"})
    assert setup.envelopes.items == ()


def test_budget_must_be_in_whole_cents(setup):
    with pytest.raises(InvalidInputError) as error:
        setup.service.create(
            setup.service.new_id(), "Essen", Decimal("10.005"), {"food"}
        )
    assert error.value.field == "budget"


def test_deleting_a_category_removes_it_from_envelopes(tmp_path):
    services = create_services(create_repositories(tmp_path))
    services.categories.prepare()
    home = next(c for c in services.categories.categories() if c.name == "Wohnen")
    services.envelopes.create(
        services.envelopes.new_id(), "Wohnen", Decimal("900"), {home.id}
    )
    services.categories.delete(home.id)
    (details,) = services.envelopes.envelopes()
    assert details.category_ids == frozenset()


def test_names_the_envelopes_that_count_a_category(setup):
    setup.service.create(setup.service.new_id(), "Wohnen", Decimal("900"), {"home"})
    setup.service.create(setup.service.new_id(), "Strom", Decimal("60"), {"power"})
    assert setup.service.envelopes_counting({"rent"}) == ["Wohnen"]
    assert setup.service.envelopes_counting({"power", "food"}) == ["Strom"]
    assert setup.service.envelopes_counting({"home", "power"}) == ["Wohnen", "Strom"]
