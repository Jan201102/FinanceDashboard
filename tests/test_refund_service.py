from decimal import Decimal

import pytest
from fakes import InMemoryRepository, transaction

from finance_dashboard.backend.application.errors import InvalidInputError
from finance_dashboard.backend.application.ledger_service import LedgerService
from finance_dashboard.backend.application.refund_service import RefundService
from finance_dashboard.backend.domain.refunds import RefundPart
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
                InMemoryRepository(),
            ),
            self.refunds,
        )


@pytest.fixture
def setup():
    return Setup()


AMOUNTS = {
    "back": "50.00",
    "rest": "10.00",
    "in-transfer": "20.00",
    "more": "15.00",
    "nothing": "0.00",
}


def candidate_ids(setup, refund_id):
    return [c.entry.transaction.id for c in setup.service.candidates(refund_id)]


def link_whole(setup, refund_id, purchase_id):
    """Link the whole refund to one purchase."""
    setup.service.link(refund_id, {purchase_id: Decimal(AMOUNTS[refund_id])})


def test_suggests_earlier_purchases_with_something_open(setup):
    # Exact amount first, then by time. "small" can take part of the refund.
    assert candidate_ids(setup, "back") == [
        "exact",
        "small",
        "shoes",
        "shop-far",
        "old",
    ]


def test_links_and_reduces_what_is_left(setup):
    link_whole(setup, "back", "shoes")
    assert setup.refunds.items == (RefundPart("back", "shoes", Decimal("50.00")),)
    remaining = {
        c.entry.transaction.id: c.remaining for c in setup.service.candidates("rest")
    }
    assert remaining["shoes"] == Decimal("10.00")
    link_whole(setup, "rest", "shoes")
    assert "shoes" not in candidate_ids(setup, "more")
    # Offered to its own refund for relinking, first because the amount is exact.
    assert candidate_ids(setup, "back")[0] == "shoes"


def test_splits_a_refund_between_purchases(setup):
    amounts = {"small": Decimal("20.00"), "shoes": Decimal("30.00")}
    setup.service.link("back", amounts)
    assert setup.refunds.items == (
        RefundPart("back", "small", Decimal("20.00")),
        RefundPart("back", "shoes", Decimal("30.00")),
    )
    assert setup.service.parts_of("back") == list(setup.refunds.items)
    remaining = {
        c.entry.transaction.id: c.remaining for c in setup.service.candidates("rest")
    }
    assert "small" not in remaining
    assert remaining["shoes"] == Decimal("30.00")


def test_relinking_replaces_all_parts(setup):
    setup.service.link("back", {"small": Decimal("20.00"), "shoes": Decimal("30.00")})
    link_whole(setup, "back", "shop-far")
    assert setup.refunds.items == (RefundPart("back", "shop-far", Decimal("50.00")),)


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
        setup.service.link(
            refund_id, {purchase_id: Decimal(AMOUNTS.get(refund_id, "1"))}
        )
    assert setup.refunds.items == ()


@pytest.mark.parametrize(
    ("amounts", "message"),
    [
        ({}, "mindestens einen Kauf"),
        ({"small": "20.00", "shoes": "20.00"}, "ganze Erstattung"),
        ({"small": "25.00", "shoes": "25.00"}, "noch offen"),
        ({"small": "0.00", "shoes": "50.00"}, "über 0"),
        ({"small": "10.005", "shoes": "39.995"}, "ganzen Cent"),
    ],
)
def test_rejects_wrong_parts(setup, amounts, message):
    amounts = {id_: Decimal(amount) for id_, amount in amounts.items()}
    with pytest.raises(InvalidInputError, match=message):
        setup.service.link("back", amounts)
    assert setup.refunds.items == ()


def test_refunds_together_cannot_exceed_the_purchase(setup):
    link_whole(setup, "back", "shoes")
    with pytest.raises(InvalidInputError):
        link_whole(setup, "more", "shoes")
    link_whole(setup, "rest", "shoes")
    assert setup.refunds.items == (
        RefundPart("back", "shoes", Decimal("50.00")),
        RefundPart("rest", "shoes", Decimal("10.00")),
    )


def test_parts_from_old_files_are_the_whole_refund(setup):
    setup.refunds.save([RefundPart("back", "shoes", None)])
    assert setup.service.parts_of("back") == [
        RefundPart("back", "shoes", Decimal("50.00"))
    ]
    remaining = {
        c.entry.transaction.id: c.remaining for c in setup.service.candidates("rest")
    }
    assert remaining["shoes"] == Decimal("10.00")


def test_older_purchases_are_listed_on_request(setup):
    assert "ancient" not in candidate_ids(setup, "back")
    older = setup.service.candidates("back", include_older=True)
    assert "ancient" in [c.entry.transaction.id for c in older]
    link_whole(setup, "back", "ancient")


def test_transfer_cannot_be_offered_as_refund(setup):
    with pytest.raises(InvalidInputError, match="Keine Umbuchung"):
        setup.service.candidates("in-transfer")
