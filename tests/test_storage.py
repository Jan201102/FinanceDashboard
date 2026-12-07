from datetime import date
from decimal import Decimal

import pytest

from finance_dashboard.backend.application.ports import StorageError
from finance_dashboard.backend.application.settings import Setting
from finance_dashboard.backend.domain.accounts import Account, AccountBalance
from finance_dashboard.backend.domain.categories import Assignment, Category
from finance_dashboard.backend.domain.deductions import DeductionPart
from finance_dashboard.backend.domain.envelopes import (
    Envelope,
    EnvelopeAccount,
    EnvelopeCategory,
)
from finance_dashboard.backend.domain.refunds import RefundPart
from finance_dashboard.backend.domain.sharing import (
    ExpenseShare,
    Group,
    Person,
    Repayment,
)
from finance_dashboard.backend.domain.ledger import SettlementDate
from finance_dashboard.backend.domain.statements import Balance, StatementTransaction
from finance_dashboard.backend.domain.transactions import Transaction
from finance_dashboard.backend.domain.transfers import TransferCorrection
from finance_dashboard.composition import create_repositories, data_directory

# All names, account numbers and amounts are made up.
ACCOUNT = Account("a1", "Girokonto", "DE00OWN")
TRANSACTION = Transaction(
    id="t1",
    account_id="a1",
    details=StatementTransaction(
        booking_date=date(2025, 8, 29),
        value_date=date(2025, 8, 30),
        amount=Decimal("-1234.50"),
        counterparty='Bäckerei "Beispiel"; Köln',
        counterparty_iban="DE00TEST",
        purpose=" Zeile 1\r\nZeile 2\nZeile 3 ",
        booking_text="Kartenverfügung",
        creditor_id="DE00CREDITOR",
    ),
)
BALANCE = AccountBalance("a1", Balance(Decimal("-0.05"), date(2025, 8, 29)))
HEADER = "id;name;iban\n"


@pytest.fixture
def repositories(tmp_path):
    return create_repositories(tmp_path / "data")


def load_accounts(tmp_path, content):
    (tmp_path / "accounts.csv").write_bytes(content)
    return create_repositories(tmp_path).accounts.load()


def test_is_empty_before_the_first_save(repositories):
    assert repositories.accounts.load() == ()


@pytest.mark.parametrize(
    ("name", "item"),
    [
        ("accounts", ACCOUNT),
        ("balances", BALANCE),
        ("transactions", TRANSACTION),
        ("transfer_corrections", TransferCorrection("t1", True)),
        ("transfer_corrections", TransferCorrection("t1", False)),
        ("categories", Category("c2", "Miete & Strom", "c1")),
        ("categories", Category("c1", "Wohnen", color_slot=7)),
        ("assignments", Assignment("t1", "", True)),
        ("settings", Setting("key", "value")),
        ("refunds", RefundPart("t2", "t1", None)),
        ("refunds", RefundPart("t2", "t1", Decimal("12.30"))),
        ("envelopes", Envelope("e1", "Haushalt; Essen", Decimal("320.50"))),
        ("envelope_categories", EnvelopeCategory("e1", "c1")),
        ("envelope_accounts", EnvelopeAccount("a1")),
        ("groups", Group("g1", "WG")),
        ("people", Person("p1", "g1", "Erika")),
        ("shares", ExpenseShare("t1", "g1", "", Decimal("10.05"))),
        ("repayments", Repayment("t2", "g1", "p1")),
        ("deductions", DeductionPart("t3", "t2", Decimal("7.25"))),
        ("settlement_dates", SettlementDate("t1", date(2025, 9, 1))),
    ],
)
def test_loads_what_was_saved(repositories, name, item):
    repository = getattr(repositories, name)
    repository.save([item, item])
    assert repository.load() == (item, item)


def test_refunds_from_before_splitting_load_as_whole_refunds(tmp_path):
    (tmp_path / "refunds.csv").write_text("refund_id;purchase_id\nt2;t1\n")
    refunds = create_repositories(tmp_path).refunds.load()
    assert refunds == (RefundPart("t2", "t1", None),)


def test_save_replaces_all_items(repositories):
    repositories.accounts.save([ACCOUNT])
    repositories.accounts.save([])
    assert repositories.accounts.load() == ()


def test_failed_save_keeps_only_the_previous_items(repositories, tmp_path):
    def failing_items():
        yield Account("a2", "Kreditkarte")
        raise RuntimeError

    repositories.accounts.save([ACCOUNT])
    with pytest.raises(RuntimeError):
        repositories.accounts.save(failing_items())
    assert repositories.accounts.load() == (ACCOUNT,)
    assert [file.name for file in (tmp_path / "data").iterdir()] == ["accounts.csv"]


def test_unwritable_file_is_reported(tmp_path):
    (tmp_path / "accounts.csv").mkdir()
    with pytest.raises(StorageError, match="gespeichert"):
        create_repositories(tmp_path).accounts.save([ACCOUNT])
    assert [file.name for file in tmp_path.iterdir()] == ["accounts.csv"]


def test_accepts_byte_order_mark_and_empty_lines(tmp_path):
    content = (HEADER + "a1;Girokonto;DE00OWN\n\n").encode("utf-8-sig")
    assert load_accounts(tmp_path, content) == (ACCOUNT,)


@pytest.mark.parametrize(
    ("content", "position"),
    [
        (b"", "Zeile 1"),
        (b"id;name\n", "Zeile 1"),
        (HEADER.encode() + b'a1;"zwei\nZeilen";\na2;zu kurz\n', "Zeile 4"),
        (HEADER.encode() + b'a1;"nicht geschlossen;\n', "Zeile 2"),
        (HEADER.encode() + "a1;Müller;\n".encode("cp1252"), "UTF-8"),
    ],
)
def test_damaged_file_is_reported_with_its_position(tmp_path, content, position):
    with pytest.raises(StorageError, match=position) as error:
        load_accounts(tmp_path, content)
    assert "accounts.csv" in str(error.value)


@pytest.mark.parametrize(
    ("valid", "invalid"),
    [
        ("-1234.50", "NaN"),
        ("-1234.50", "-1234,50"),
        ("-1234.50", "-1234.505"),
        ("2025-08-29", "29.08.2025"),
    ],
)
def test_invalid_value_is_reported(tmp_path, valid, invalid):
    repository = create_repositories(tmp_path).transactions
    repository.save([TRANSACTION])
    path = tmp_path / "transactions.csv"
    path.write_bytes(path.read_bytes().replace(valid.encode(), invalid.encode()))
    with pytest.raises(StorageError, match=f"Zeile 2.*{invalid}"):
        repository.load()


def test_data_directory_can_be_overridden(monkeypatch, tmp_path):
    monkeypatch.setenv("FINANCE_DASHBOARD_DATA", str(tmp_path))
    assert data_directory() == tmp_path


def test_default_data_directory_is_named_after_the_app(monkeypatch):
    monkeypatch.delenv("FINANCE_DASHBOARD_DATA", raising=False)
    assert data_directory().is_absolute()
    assert data_directory().name == "FinanceDashboard"


def test_reads_categories_from_before_colors_were_stored(tmp_path):
    (tmp_path / "categories.csv").write_text("id;name;parent_id\nc1;Wohnen;\n", "utf-8")
    repository = create_repositories(tmp_path).categories
    assert repository.load() == (Category("c1", "Wohnen"),)
    repository.save(repository.load())
    assert (
        (tmp_path / "categories.csv")
        .read_text("utf-8")
        .startswith("id;name;parent_id;color_slot")
    )


@pytest.mark.parametrize("slot", ["8", "-1", "x"])
def test_rejects_unknown_color(tmp_path, slot):
    path = tmp_path / "categories.csv"
    path.write_text(f"id;name;parent_id;color_slot\nc1;Wohnen;;{slot}\n", "utf-8")
    with pytest.raises(StorageError, match="Zeile 2"):
        create_repositories(tmp_path).categories.load()
