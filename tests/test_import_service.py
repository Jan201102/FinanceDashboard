from datetime import date
from decimal import Decimal

import pytest
from fakes import InMemoryRepository, details, transaction

from finance_dashboard.backend.application.errors import InvalidInputError
from finance_dashboard.backend.application.import_service import ImportService
from finance_dashboard.backend.application.ports import StorageError
from finance_dashboard.backend.domain.accounts import Account, AccountBalance
from finance_dashboard.backend.domain.statements import (
    Balance,
    InvalidStatementError,
    Statement,
)


class StubFormat:
    """Returns the statement that the test passes instead of file content."""

    name = "Test"

    def parse(self, content):
        return content


class Bank:
    def __init__(self):
        self.accounts = InMemoryRepository(
            Account("giro", "Girokonto"), Account("savings", "Tagesgeld", "DE00SAVINGS")
        )
        self.balances = InMemoryRepository()
        self.transactions = InMemoryRepository()
        self.categorized_counts = []
        self.service = ImportService(
            [StubFormat()],
            self.accounts,
            self.balances,
            self.transactions,
            categorize_unassigned=self._categorize,
        )

    def _categorize(self):
        self.categorized_counts.append(len(self.transactions.items))

    def preview(self, *transactions, balance=None, iban="", account_id="giro"):
        statement = Statement(transactions, balance, iban)
        return self.service.preview(statement, StubFormat(), account_id)

    def run(self, *transactions, entered=None, **values):
        return self.service.commit(self.preview(*transactions, **values), entered)

    @property
    def balance(self):
        (stored,) = self.balances.items
        return stored.balance


@pytest.fixture
def bank():
    return Bank()


def balance(amount, day):
    return Balance(Decimal(amount), date(2025, 8, day))


def test_preview_saves_nothing(bank):
    bank.preview(details(), balance=balance("1", 15), iban="DE00GIRO")
    assert bank.transactions.items == bank.balances.items == ()
    assert bank.accounts.items[0].iban == ""


def test_overlapping_exports_create_no_duplicates(bank):
    end = balance("1", 20)
    first, second, third = details(day=14), details(day=15), details(day=16)
    assert bank.run(second, first, balance=end) == 2
    preview = bank.preview(third, second, balance=end)
    assert [row.is_duplicate for row in preview.rows] == [False, True]
    assert bank.service.commit(preview, None) == 1
    assert bank.service.commit(preview, None) == 0
    saved = [t.details for t in bank.transactions.items]
    assert saved == [second, first, third]


def test_identical_transactions_are_kept(bank):
    end = balance("1", 15)
    assert bank.run(details(), details(), balance=end) == 2
    assert bank.run(details(), details(), details(), balance=end) == 1
    assert len({t.id for t in bank.transactions.items}) == 3


def test_other_accounts_do_not_count_as_duplicates(bank):
    bank.transactions.save([transaction("s1", account_id="savings")])
    assert bank.run(details(), balance=balance("1", 15)) == 1


def test_older_file_does_not_replace_newer_balance(bank):
    bank.run(details(day=20), balance=balance("50", 20))
    bank.run(details(day=10), balance=balance("60", 10))
    assert bank.balance == balance("50", 20)


@pytest.mark.parametrize("is_later_first", [True, False])
def test_balance_of_the_same_day_comes_from_the_later_export(bank, is_later_first):
    morning, evening = details(purpose="Morgens"), details(purpose="Abends")
    exports = [((morning,), balance("90", 15)), ((evening, morning), balance("80", 15))]
    for transactions, end in reversed(exports) if is_later_first else exports:
        bank.run(*transactions, balance=end)
    assert bank.balance == balance("80", 15)


def test_missing_balance_must_be_entered(bank):
    preview = bank.preview(details())
    assert preview.needs_balance
    assert preview.suggested_balance is None
    with pytest.raises(InvalidInputError):
        bank.service.commit(preview, None)
    assert bank.transactions.items == ()
    bank.service.commit(preview, balance("70", 15))
    assert bank.balance == balance("70", 15)


def test_suggests_balance_if_one_is_known(bank):
    bank.balances.save([AccountBalance("giro", balance("100", 15))])
    preview = bank.preview(details(day=15), details(day=18))
    assert preview.suggested_balance == balance("90", 18)


def test_empty_file_needs_no_balance(bank):
    assert bank.run() == 0
    assert bank.balances.items == ()


def test_iban_of_the_export_is_stored(bank):
    bank.run(iban="DE00 giro")
    assert bank.accounts.items[0].iban == "DE00GIRO"


@pytest.mark.parametrize(
    ("iban", "account_id", "reason"),
    [
        ("DE00SAVINGS", "giro", "gehört zum Konto „Tagesgeld“"),
        ("DE00OTHER", "savings", "gehört zur IBAN DE00OTHER"),
    ],
)
def test_rejects_file_of_another_account(bank, iban, account_id, reason):
    with pytest.raises(InvalidStatementError, match=reason):
        bank.preview(details(), iban=iban, account_id=account_id)


def test_later_export_of_the_same_day_can_add_an_earlier_booking(bank):
    first, late = details(day=10), details(day=14)
    bank.run(first, balance=balance("90", 15))
    bank.run(late, first, balance=balance("80", 15))
    assert bank.balance == balance("80", 15)


def test_longer_export_of_the_same_day_keeps_the_balance(bank):
    bank.run(details(day=15), balance=balance("80", 15))
    bank.run(details(day=1), balance=balance("90", 15))
    assert bank.balance == balance("80", 15)


def test_interrupted_import_can_be_repeated(bank):
    preview = bank.preview(details(), balance=balance("90", 15))
    bank.transactions.fails_to_save = True
    with pytest.raises(StorageError):
        bank.service.commit(preview, None)
    bank.transactions.fails_to_save = False
    assert bank.service.commit(preview, None) == 1
    assert bank.balance == balance("90", 15)


def test_categorizes_after_saving_even_if_nothing_is_new(bank):
    bank.run(details(), balance=balance("90", 15))
    bank.run(details(), balance=balance("90", 15))
    assert bank.categorized_counts == [1, 1]
