from decimal import Decimal

import pytest
from fakes import InMemoryRepository, transaction

from finance_dashboard.backend.application.errors import InvalidInputError
from finance_dashboard.backend.application.ledger_service import LedgerService
from finance_dashboard.backend.domain.accounts import Account
from finance_dashboard.backend.domain.categories import Assignment, Category
from finance_dashboard.backend.domain.ledger import EntryKind
from finance_dashboard.backend.domain.refunds import Refund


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
    refunds.save([Refund("income", "expense")])
    entries = {entry.transaction.id: entry for entry in service.entries()}
    refund = entries["income"]
    assert (refund.kind, refund.category_id) == (EntryKind.REFUND, "living")
    assert refund.own_amount == Decimal("30.00")
    assert not refund.accepts_category


def test_link_to_a_missing_purchase_is_ignored(service, refunds):
    refunds.save([Refund("income", "deleted")])
    assert kinds(service.entries())["income"] is EntryKind.INCOME


def test_linked_transaction_is_no_transfer(service, refunds):
    refunds.save([Refund("in", "expense")])
    assert kinds(service.entries())["out"] is EntryKind.EXPENSE
    service.set_transfer({"income"}, True)
    with pytest.raises(InvalidInputError):
        service.set_transfer({"in"}, True)
    with pytest.raises(InvalidInputError):
        service.set_transfer({"expense", "income"}, True)


def test_link_to_a_missing_transaction_does_not_block_transfers(service, refunds):
    refunds.save([Refund("in", "deleted")])
    assert kinds(service.entries())["in"] is EntryKind.TRANSFER
    service.set_transfer({"in"}, True)
