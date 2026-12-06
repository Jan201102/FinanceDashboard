from decimal import Decimal

import pytest
from fakes import InMemoryRepository, transaction

from finance_dashboard.backend.application.errors import InvalidInputError
from finance_dashboard.backend.application.ledger_service import LedgerService
from finance_dashboard.backend.application.refund_service import RefundService
from finance_dashboard.backend.domain.refunds import Refund
from finance_dashboard.backend.domain.transfers import TransferCorrection


class Setup:
    def __init__(self):
        self.refunds = InMemoryRepository()
        self.corrections = InMemoryRepository(
            TransferCorrection("transfer", True),
            TransferCorrection("in-transfer", True),
        )
        transactions = InMemoryRepository(
            transaction("shoes", amount="-60.00", day=3),
            transaction("shop-far", amount="-80.00", day=1),
            transaction("small", amount="-20.00", day=14),
            transaction("transfer", amount="-90.00", day=12),
            transaction("old", amount="-70.00", day=1, month=1),
            transaction("later", amount="-75.00", day=25),
            transaction("back", amount="50.00", day=20),
            transaction("rest", amount="10.00", day=21),
            transaction("exact", amount="-50.00", day=2, iban="DE00OTHER"),
            transaction("in-transfer", amount="20.00", day=22),
            transaction("more", amount="15.00", day=23),
            transaction("nothing", amount="0.00", day=23),
            transaction("ancient", amount="-99.00", year=2023),
        )
        self.service = RefundService(
            LedgerService(
                InMemoryRepository(),
                transactions,
                self.corrections,
                InMemoryRepository(),
                InMemoryRepository(),
                self.refunds,
                InMemoryRepository(),
                InMemoryRepository(),
                InMemoryRepository(),
            ),
            self.refunds,
        )


@pytest.fixture
def setup():
    return Setup()


def candidate_ids(setup, refund_id):
    return [c.entry.transaction.id for c in setup.service.candidates(refund_id)]


def test_suggests_earlier_purchases_that_are_large_enough(setup):
    assert candidate_ids(setup, "back") == ["exact", "shoes", "shop-far", "old"]


def test_links_and_reduces_what_is_left(setup):
    setup.service.link("back", "shoes")
    assert setup.refunds.items == (Refund("back", "shoes"),)
    remaining = {
        c.entry.transaction.id: c.remaining for c in setup.service.candidates("rest")
    }
    assert remaining["shoes"] == Decimal("10.00")
    setup.service.link("rest", "shoes")
    # Offered to its own refund for relinking, first because the amount is exact.
    assert candidate_ids(setup, "back")[0] == "shoes"


def test_relinking_replaces_the_link(setup):
    setup.service.link("back", "shoes")
    setup.service.link("back", "shop-far")
    assert setup.refunds.items == (Refund("back", "shop-far"),)


@pytest.mark.parametrize(
    ("refund_id", "purchase_id"),
    [
        ("back", "small"),
        ("back", "transfer"),
        ("back", "later"),
        ("shoes", "shop-far"),
        ("back", "deleted"),
        ("rest", "back"),
        ("in-transfer", "shoes"),
        ("nothing", "shoes"),
    ],
)
def test_rejects_impossible_link(setup, refund_id, purchase_id):
    with pytest.raises(InvalidInputError):
        setup.service.link(refund_id, purchase_id)
    assert setup.refunds.items == ()


def test_refunds_together_cannot_exceed_the_purchase(setup):
    setup.service.link("back", "shoes")
    with pytest.raises(InvalidInputError):
        setup.service.link("more", "shoes")
    setup.service.link("rest", "shoes")
    assert setup.refunds.items == (Refund("back", "shoes"), Refund("rest", "shoes"))


def test_older_purchases_are_listed_on_request(setup):
    assert "ancient" not in candidate_ids(setup, "back")
    older = setup.service.candidates("back", include_older=True)
    assert "ancient" in [c.entry.transaction.id for c in older]
    setup.service.link("back", "ancient")


def test_transfer_cannot_be_offered_as_refund(setup):
    with pytest.raises(InvalidInputError, match="Keine Umbuchung"):
        setup.service.candidates("in-transfer")
