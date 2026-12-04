from decimal import Decimal

import pytest
from fakes import InMemoryRepository, transaction

from finance_dashboard.backend.application.ledger_service import LedgerService
from finance_dashboard.backend.domain.accounts import Account
from finance_dashboard.backend.domain.categories import Assignment, Category
from finance_dashboard.backend.domain.ledger import EntryKind


@pytest.fixture
def service():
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
