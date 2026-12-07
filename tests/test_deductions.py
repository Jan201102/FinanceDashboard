from dataclasses import replace
from decimal import Decimal

import pytest
from fakes import InMemoryRepository, transaction

from finance_dashboard.backend.application.deduction_service import DeductionService
from finance_dashboard.backend.application.errors import InvalidInputError
from finance_dashboard.backend.application.ledger_service import LedgerService
from finance_dashboard.backend.application.refund_service import RefundService
from finance_dashboard.backend.application.sharing_service import SharingService
from finance_dashboard.backend.domain.accounts import Account
from finance_dashboard.backend.domain.analysis import (
    Period,
    income_total,
    spending_by_category,
)
from finance_dashboard.backend.domain.deductions import DeductionPart, valid_parts
from finance_dashboard.backend.domain.ledger import EntryKind
from finance_dashboard.backend.domain.refunds import RefundPart
from finance_dashboard.backend.domain.transfers import TransferCorrection

AUGUST = Period(2025, 8)


def from_employer(item):
    return replace(item, details=replace(item.details, counterparty="Arbeitgeber AG"))


class Setup:
    def __init__(self):
        self.deductions = InMemoryRepository()
        self.refunds = InMemoryRepository(RefundPart("refund-in", "shoes", None))
        transactions = InMemoryRepository(
            from_employer(transaction("salary", amount="1000.00", day=1)),
            transaction("shoes", amount="-5.00", day=2),
            transaction("cash1", amount="20.00", day=3),
            transaction("card-income", account_id="card", amount="40.00", day=4),
            transaction("cash2", amount="20.00", day=5),
            transaction("refund-in", amount="5.00", day=6),
            transaction("forward", amount="-20.00", day=10),
            transaction("transfer-out", amount="-15.00", day=11),
            from_employer(transaction("clawback", amount="-50.00", day=12)),
            transaction("late", amount="30.00", day=20),
            transaction("old", amount="100.00", year=2023),
        )
        self.ledger = LedgerService(
            InMemoryRepository(Account("giro", "Giro"), Account("card", "Karte")),
            transactions,
            InMemoryRepository(TransferCorrection("transfer-out", True)),
            InMemoryRepository(),
            InMemoryRepository(),
            self.refunds,
            InMemoryRepository(),
            InMemoryRepository(),
            self.deductions,
            InMemoryRepository(),
        )
        self.service = DeductionService(self.ledger, self.deductions)

    def entry(self, id_):
        return self.ledger.entry(id_)


@pytest.fixture
def setup():
    return Setup()


def candidate_ids(setup, deduction_id, include_older=False):
    candidates = setup.service.candidates(deduction_id, include_older)
    return [c.entry.transaction.id for c in candidates]


def amounts(**values):
    return {key.replace("_", "-"): Decimal(value) for key, value in values.items()}


def test_suggests_earlier_incomes_closest_in_time_first(setup):
    # The salary comes last because it is from another counterparty.
    assert candidate_ids(setup, "forward") == [
        "cash2",
        "card-income",
        "cash1",
        "salary",
    ]
    assert candidate_ids(setup, "forward", include_older=True) == [
        "cash2",
        "card-income",
        "cash1",
        "old",
        "salary",
    ]


def test_suggests_incomes_of_the_same_counterparty_first(setup):
    assert candidate_ids(setup, "clawback")[0] == "salary"


def test_deduction_reduces_income_and_is_no_spending(setup):
    entries = setup.ledger.entries()
    income_before = income_total(entries, AUGUST)
    spending_before = spending_by_category(entries, AUGUST)

    setup.service.link("forward", amounts(cash1="10", cash2="10"))

    assert setup.deductions.items == (
        DeductionPart("forward", "cash1", Decimal("10")),
        DeductionPart("forward", "cash2", Decimal("10")),
    )
    entries = setup.ledger.entries()
    assert income_total(entries, AUGUST) == income_before - Decimal("20.00")
    spending = spending_by_category(entries, AUGUST)
    assert spending[None] == spending_before[None] - Decimal("20.00")
    forward = setup.entry("forward")
    assert (forward.kind, forward.own_amount) == (EntryKind.DEDUCTION, Decimal("-20"))
    assert forward.category_id is None and forward.is_linked
    assert setup.entry("cash1").has_deductions
    assert not setup.entry("salary").has_deductions


def test_deduction_counts_for_the_account_of_its_incomes(setup):
    setup.service.link("forward", amounts(card_income="20"))
    forward = setup.entry("forward")
    assert (forward.transaction.account_id, forward.account_id) == ("giro", "card")


def test_other_deductions_reduce_what_is_open(setup):
    setup.service.link("forward", amounts(cash1="15", cash2="5"))
    remaining = {
        c.entry.transaction.id: c.remaining
        for c in setup.service.candidates("clawback")
    }
    assert remaining["cash1"] == Decimal("5.00")
    assert remaining["cash2"] == Decimal("15.00")
    # Its own parts do not count, so it can be linked again.
    setup.service.link("forward", amounts(cash1="20"))
    assert setup.deductions.items == (DeductionPart("forward", "cash1", Decimal("20")),)
    assert setup.service.parts_of("forward") == list(setup.deductions.items)


def test_fully_deducted_income_is_not_suggested(setup):
    setup.service.link("forward", amounts(cash1="20"))
    assert "cash1" not in candidate_ids(setup, "clawback")


def test_unlinking_makes_it_an_expense_again(setup):
    setup.service.link("forward", amounts(cash1="20"))
    setup.service.unlink("forward")
    assert setup.deductions.items == ()
    assert setup.entry("forward").kind is EntryKind.EXPENSE
    assert not setup.entry("cash1").has_deductions


@pytest.mark.parametrize(
    ("deduction_id", "parts", "message"),
    [
        ("forward", {}, "mindestens eine Einnahme"),
        ("forward", amounts(late="20"), "vor dem Abzug"),
        ("forward", amounts(cash1="10", card_income="10"), "einem Konto"),
        ("forward", amounts(cash1="25"), "noch offen"),
        ("forward", amounts(cash1="10"), "ganzen Abzug"),
        ("forward", amounts(cash1="0", cash2="20"), "über 0"),
        ("forward", amounts(cash1="10.005", cash2="9.995"), "ganzen Cent"),
        ("forward", amounts(refund_in="5", cash1="15"), "nur Einnahmen"),
        ("forward", amounts(shoes="20"), "nur Einnahmen"),
        ("forward", amounts(deleted="20"), "gibt es nicht mehr"),
        ("transfer-out", amounts(salary="15"), "Umbuchung"),
        ("shoes", amounts(salary="5"), "nicht erstattet"),
        ("salary", amounts(cash1="10"), "muss eine Ausgabe"),
    ],
)
def test_rejects_invalid_links(setup, deduction_id, parts, message):
    with pytest.raises(InvalidInputError, match=message):
        setup.service.link(deduction_id, parts)
    assert setup.deductions.items == ()


def test_candidates_explain_why_a_payment_is_no_deduction(setup):
    with pytest.raises(InvalidInputError, match="Umbuchung"):
        setup.service.candidates("transfer-out")


def test_deducted_income_cannot_be_refund_or_repayment(setup):
    setup.service.link("forward", amounts(cash1="20"))
    with pytest.raises(InvalidInputError, match="Abzug"):
        RefundService(setup.ledger, setup.refunds).link(
            "cash1", {"shoes": Decimal("20.00")}
        )
    sharing = SharingService(
        setup.ledger,
        InMemoryRepository(),
        InMemoryRepository(),
        InMemoryRepository(),
        InMemoryRepository(),
    )
    with pytest.raises(InvalidInputError, match="Abzug"):
        sharing.repay("cash1", "group", "person")


def test_linked_payments_cannot_be_transfers(setup):
    setup.service.link("forward", amounts(cash1="20"))
    for id_ in ("forward", "cash1"):
        with pytest.raises(InvalidInputError, match="Abzug"):
            setup.ledger.set_transfer({id_}, True)


def test_parts_of_deleted_transactions_are_ignored():
    parts = [
        DeductionPart("d", "i1", Decimal(1)),
        DeductionPart("d", "gone", Decimal(1)),
        DeductionPart("gone", "i1", Decimal(1)),
    ]
    assert valid_parts(parts, {"d", "i1"}) == parts[:1]
