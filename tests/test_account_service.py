from datetime import date
from decimal import Decimal

import pytest
from fakes import InMemoryRepository, transaction

from finance_dashboard.backend.application.account_service import AccountService
from finance_dashboard.backend.application.errors import InvalidInputError
from finance_dashboard.backend.application.ports import StorageError
from finance_dashboard.backend.domain.accounts import Account, AccountBalance
from finance_dashboard.backend.domain.categories import Assignment
from finance_dashboard.backend.domain.statements import Balance
from finance_dashboard.backend.domain.transfers import TransferCorrection

GIRO = Account("giro", "Girokonto", "DE00GIRO")
CARD = Account("card", "Kreditkarte")


@pytest.fixture
def repositories():
    return {
        "accounts": InMemoryRepository(GIRO, CARD),
        "balances": InMemoryRepository(
            AccountBalance("giro", Balance(Decimal("100.00"), date(2025, 8, 15)))
        ),
        "transactions": InMemoryRepository(
            transaction("g1", day=15),
            transaction("g2", day=16, amount="-5.50"),
            transaction("c1", account_id="card", day=17),
        ),
        "assignments": InMemoryRepository(
            Assignment("g1", "living", True), Assignment("c1", "living", False)
        ),
        "transfer_corrections": InMemoryRepository(
            TransferCorrection("g1", True), TransferCorrection("c1", True)
        ),
    }


@pytest.fixture
def service(repositories):
    return AccountService(
        repositories["accounts"],
        repositories["balances"],
        repositories["transactions"],
        links=[repositories["transfer_corrections"], repositories["assignments"]],
    )


def test_balance_includes_only_own_transactions_after_its_date(service):
    giro, card = service.summaries()
    assert giro.balance == Balance(Decimal("94.50"), date(2025, 8, 16))
    assert giro.transaction_count == 2
    assert card.balance is None


def test_creates_account_with_clean_values(service):
    created = service.create("  Tagesgeld ", "de00 savings")
    assert (created.name, created.iban) == ("Tagesgeld", "DE00SAVINGS")
    assert service.accounts() == (GIRO, CARD, created)


def test_renames_account_without_changing_the_order(service):
    service.update("giro", "Hauptkonto", "DE00GIRO")
    assert [a.name for a in service.accounts()] == ["Hauptkonto", "Kreditkarte"]


@pytest.mark.parametrize(
    ("name", "iban"), [(" ", ""), ("KREDITKARTE", ""), ("Neu", "DE00 GIRO")]
)
def test_rejects_invalid_account(service, name, iban):
    with pytest.raises(InvalidInputError):
        service.create(name, iban)
    assert service.accounts() == (GIRO, CARD)


def test_rejects_name_of_another_account_when_renaming(service):
    with pytest.raises(InvalidInputError):
        service.update("giro", "Kreditkarte", "")


def test_delete_removes_everything_of_the_account_only(service, repositories):
    service.delete("giro")
    assert repositories["accounts"].items == (CARD,)
    assert repositories["balances"].items == ()
    assert [t.id for t in repositories["transactions"].items] == ["c1"]
    corrections = repositories["transfer_corrections"].items
    assert corrections == (TransferCorrection("c1", True),)
    assert repositories["assignments"].items == (Assignment("c1", "living", False),)


def test_interrupted_delete_leaves_no_link_without_transaction(service, repositories):
    repositories["transactions"].fails_to_save = True
    with pytest.raises(StorageError):
        service.delete("giro")
    assert GIRO in repositories["accounts"].items
    corrections = repositories["transfer_corrections"].items
    assert corrections == (TransferCorrection("c1", True),)
