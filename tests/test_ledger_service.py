from datetime import date
from decimal import Decimal

import pytest
from fakes import InMemoryRepository, transaction

from finance_dashboard.backend.application.analysis_service import AnalysisService
from finance_dashboard.backend.application.errors import InvalidInputError
from finance_dashboard.backend.application.ledger_service import LedgerService
from finance_dashboard.backend.domain.accounts import Account
from finance_dashboard.backend.domain.analysis import (
    Period,
    contributions,
    income_total,
    spending_by_category,
)
from finance_dashboard.backend.domain.categories import Assignment, Category
from finance_dashboard.backend.domain.ledger import (
    EntryKind,
    EntryPart,
    SettlementDate,
)
from finance_dashboard.backend.domain.refunds import RefundPart


@pytest.fixture
def refunds():
    return InMemoryRepository()


@pytest.fixture
def service(refunds):
    return LedgerService(
        InMemoryRepository(
            Account("giro", "Girokonto", "DE00GIRO"), Account("card", "Kreditkarte")
        ),
        InMemoryRepository(
            transaction("expense", amount="-25.00"),
            transaction("income", amount="30.00"),
            transaction("out", amount="-10.00"),
            transaction("in", account_id="card", amount="10.00"),
        ),
        InMemoryRepository(),
        InMemoryRepository(Category("living", "Lebenshaltung")),
        InMemoryRepository(
            Assignment("expense", "living", True),
            Assignment("income", "deleted", True),
            Assignment("out", "living", True),
        ),
        refunds,
        InMemoryRepository(),
        InMemoryRepository(),
        InMemoryRepository(),
        InMemoryRepository(),
    )


def kinds(entries):
    return {entry.transaction.id: entry.kind for entry in entries}


def test_transfers_are_neither_income_nor_spending(service):
    assert {e.transaction.id: (e.kind, e.own_amount) for e in service.entries()} == {
        "expense": (EntryKind.EXPENSE, Decimal("-25.00")),
        "income": (EntryKind.INCOME, Decimal("30.00")),
        "out": (EntryKind.TRANSFER, 0),
        "in": (EntryKind.TRANSFER, 0),
    }


def test_account_filter_does_not_affect_transfer_detection(service):
    assert kinds(service.entries({"card"})) == {"in": EntryKind.TRANSFER}
    assert service.entries(set()) == []


def test_transfer_can_be_corrected_and_corrected_back(service):
    service.set_transfer({"out", "in"}, False)
    service.set_transfer({"expense"}, True)
    assert kinds(service.entries()) == {
        "expense": EntryKind.TRANSFER,
        "income": EntryKind.INCOME,
        "out": EntryKind.EXPENSE,
        "in": EntryKind.INCOME,
    }
    service.set_transfer({"out", "in"}, True)
    service.set_transfer({"expense"}, False)
    assert kinds(service.entries())["out"] is EntryKind.TRANSFER
    assert kinds(service.entries())["expense"] is EntryKind.EXPENSE


def test_unknown_category_is_unassigned_and_transfers_need_none(service):
    entries = {entry.transaction.id: entry for entry in service.entries()}
    assert entries["expense"].category_id == "living"
    assert entries["income"].category_id is None
    assert entries["out"].category_id is None
    assert [id_ for id_, entry in entries.items() if entry.is_unassigned] == ["income"]


def test_refund_has_the_category_of_its_purchase(service, refunds):
    refunds.save([RefundPart("income", "expense", None)])
    entries = {entry.transaction.id: entry for entry in service.entries()}
    refund = entries["income"]
    assert (refund.kind, refund.category_id) == (EntryKind.REFUND, "living")
    assert refund.own_amount == Decimal("30.00")
    assert not refund.accepts_category


def test_link_to_a_missing_purchase_is_ignored(service, refunds):
    refunds.save([RefundPart("income", "deleted", None)])
    assert kinds(service.entries())["income"] is EntryKind.INCOME


def test_linked_transaction_is_no_transfer(service, refunds):
    refunds.save([RefundPart("in", "expense", None)])
    assert kinds(service.entries())["out"] is EntryKind.EXPENSE
    service.set_transfer({"income"}, True)
    with pytest.raises(InvalidInputError):
        service.set_transfer({"in"}, True)
    with pytest.raises(InvalidInputError):
        service.set_transfer({"expense", "income"}, True)


def test_link_to_a_missing_transaction_does_not_block_transfers(service, refunds):
    refunds.save([RefundPart("in", "deleted", None)])
    assert kinds(service.entries())["in"] is EntryKind.TRANSFER
    service.set_transfer({"in"}, True)


@pytest.fixture
def health():
    """Two purchases in different categories and accounts, refunded at once."""
    return LedgerService(
        InMemoryRepository(Account("giro", "Girokonto"), Account("card", "Karte")),
        InMemoryRepository(
            transaction("pharmacy", amount="-20.00", day=2),
            transaction("doctor", account_id="card", amount="-30.00", day=3),
            transaction("insurance", amount="40.00", day=20),
        ),
        InMemoryRepository(),
        InMemoryRepository(Category("drugs", "Medikamente"), Category("dr", "Arzt")),
        InMemoryRepository(
            Assignment("pharmacy", "drugs", True), Assignment("doctor", "dr", True)
        ),
        InMemoryRepository(
            RefundPart("insurance", "pharmacy", Decimal("15.00")),
            RefundPart("insurance", "doctor", Decimal("25.00")),
        ),
        InMemoryRepository(),
        InMemoryRepository(),
        InMemoryRepository(),
        InMemoryRepository(),
    )


def test_refund_of_several_purchases_counts_for_each(health):
    refund = {e.transaction.id: e for e in health.entries()}["insurance"]
    assert (refund.kind, refund.own_amount) == (EntryKind.REFUND, Decimal("40.00"))
    assert refund.category_id is None
    assert refund.category_ids == {"drugs", "dr"}
    assert refund.parts == (
        EntryPart("drugs", "giro", Decimal("15.00"), date(2025, 8, 2)),
        EntryPart("dr", "card", Decimal("25.00"), date(2025, 8, 3)),
    )
    assert spending_by_category(health.entries(), Period(2025, 8)) == {
        "drugs": Decimal("5.00"),
        "dr": Decimal("5.00"),
    }


def test_account_filter_keeps_only_the_parts_of_its_purchases(health):
    entries = {e.transaction.id: e for e in health.entries({"card"})}
    assert set(entries) == {"doctor", "insurance"}
    refund = entries["insurance"]
    assert refund.own_amount == Decimal("25.00")
    assert refund.parts == (
        EntryPart("dr", "card", Decimal("25.00"), date(2025, 8, 3)),
    )
    assert (refund.category_id, refund.account_id) == ("dr", "card")
    assert spending_by_category(entries.values(), Period(2025, 8)) == {
        "dr": Decimal("5.00")
    }


def test_refund_of_several_purchases_contributes_its_part_to_each(health):
    parts = contributions(health.entries(), Period(2025, 8), "drugs")
    assert [(c.entry.transaction.id, c.amount) for c in parts] == [
        ("insurance", Decimal("-15.00")),
        ("pharmacy", Decimal("20.00")),
    ]


def test_refund_of_two_purchases_in_one_category_is_one_contribution():
    service = LedgerService(
        InMemoryRepository(Account("giro", "Girokonto")),
        InMemoryRepository(
            transaction("first", amount="-20.00", day=3, month=7),
            transaction("second", amount="-30.00", day=20, month=7),
            transaction("insurance", amount="40.00", day=5),
        ),
        InMemoryRepository(),
        InMemoryRepository(Category("drugs", "Medikamente")),
        InMemoryRepository(
            Assignment("first", "drugs", True), Assignment("second", "drugs", True)
        ),
        InMemoryRepository(
            RefundPart("insurance", "first", Decimal("15.00")),
            RefundPart("insurance", "second", Decimal("25.00")),
        ),
        InMemoryRepository(),
        InMemoryRepository(),
        InMemoryRepository(),
        InMemoryRepository(),
    )
    year = contributions(service.entries(), Period(2025), "drugs")
    assert [(c.entry.transaction.id, c.amount) for c in year] == [
        ("insurance", Decimal("-40.00")),
        ("second", Decimal("30.00")),
        ("first", Decimal("20.00")),
    ]
    assert year[0].count_days == (date(2025, 7, 3), date(2025, 7, 20))


@pytest.fixture
def rent_service():
    """Rent for September paid on 30 August, and a refund of part of it."""
    return LedgerService(
        InMemoryRepository(Account("giro", "Girokonto")),
        InMemoryRepository(
            transaction("rent", amount="-800.00", day=30),
            transaction("rent-back", amount="50.00", day=5, month=9),
            transaction("salary", amount="2000.00", day=31),
        ),
        InMemoryRepository(),
        InMemoryRepository(Category("home", "Wohnen"), Category("pay", "Gehalt")),
        InMemoryRepository(
            Assignment("rent", "home", True), Assignment("salary", "pay", True)
        ),
        InMemoryRepository(RefundPart("rent-back", "rent", None)),
        InMemoryRepository(),
        InMemoryRepository(),
        InMemoryRepository(),
        settlement_dates=InMemoryRepository(),
    )


def test_settlement_date_moves_a_transaction_and_its_refund(rent_service):
    september = date(2025, 9, 1)
    rent_service.set_settlement_date({"rent", "salary"}, september)
    entries = {e.transaction.id: e for e in rent_service.entries()}
    assert entries["rent"].count_date == september
    assert entries["rent"].transaction.details.booking_date == date(2025, 8, 30)
    assert spending_by_category(rent_service.entries(), Period(2025, 8)) == {}
    assert spending_by_category(rent_service.entries(), Period(2025, 9)) == {
        "home": Decimal("750.00")
    }
    assert income_total(rent_service.entries(), Period(2025, 9)) == Decimal("2000.00")


def test_settlement_date_can_be_reset(rent_service):
    rent_service.set_settlement_date({"rent"}, date(2025, 9, 1))
    rent_service.set_settlement_date({"rent"}, None)
    assert rent_service.entry("rent").settlement_date is None
    # The booking date itself is no change and is not stored.
    rent_service.set_settlement_date({"rent"}, date(2025, 8, 30))
    assert rent_service.entry("rent").settlement_date is None
    assert rent_service.entry("rent").count_date == date(2025, 8, 30)


def test_refund_has_no_settlement_date_of_its_own(rent_service):
    with pytest.raises(InvalidInputError, match="Kauf"):
        rent_service.set_settlement_date({"rent-back"}, date(2025, 9, 1))


def test_refund_keeps_a_date_from_before_it_was_linked_only_in_storage():
    dates = InMemoryRepository(SettlementDate("back", date(2025, 2, 1)))
    service = LedgerService(
        InMemoryRepository(Account("giro", "Girokonto")),
        InMemoryRepository(
            transaction("buy", amount="-60.00", day=1),
            transaction("back", amount="20.00", day=5),
        ),
        InMemoryRepository(),
        InMemoryRepository(),
        InMemoryRepository(),
        InMemoryRepository(RefundPart("back", "buy", None)),
        InMemoryRepository(),
        InMemoryRepository(),
        InMemoryRepository(),
        settlement_dates=dates,
    )
    refund = service.entry("back")
    assert refund.settlement_date is None
    assert [part.count_date for part in refund.parts] == [date(2025, 8, 1)]
    # Resetting is allowed for refunds and removes the stored date.
    service.set_settlement_date({"back"}, None)
    assert dates.items == ()


def test_settlement_date_of_a_deleted_transaction_is_reported(rent_service):
    with pytest.raises(InvalidInputError, match="nicht mehr"):
        rent_service.set_settlement_date({"gone"}, date(2025, 9, 1))


def test_analysis_starts_at_the_latest_settlement_date(rent_service):
    rent_service.set_settlement_date({"salary"}, date(2025, 10, 1))
    analysis = AnalysisService(rent_service, InMemoryRepository())
    assert analysis.latest_date() == date(2025, 10, 1)
