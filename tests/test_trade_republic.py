from datetime import date
from decimal import Decimal

import pytest

from finance_dashboard.backend.adapters.formats import available_formats
from finance_dashboard.backend.adapters.formats.trade_republic import FORMAT
from finance_dashboard.backend.domain.statements import (
    InvalidStatementError,
    StatementTransaction,
)

# All names, account numbers, amounts and IDs are made up.
HEADER = (
    '"datetime","date","account_type","category","type","asset_class","name",'
    '"symbol","shares","price","amount","fee","tax","currency","original_amount",'
    '"original_currency","fx_rate","description","transaction_id",'
    '"counterparty_name","counterparty_iban","payment_reference","mcc_code"\n'
)


def row(
    kind="CARD_TRANSACTION",
    name="BAECKEREI BEISPIEL",
    amount="-12.500000",
    day="2026-08-02",
    timestamp="2026-08-02T08:00:00.000000Z",
    description="BAECKEREI BEISPIEL",
    counterparty="",
    iban="",
    currency="EUR",
    fee="",
    tax="",
    original=("", "", ""),
    account_type="DEFAULT",
    category="CASH",
):
    cells = [
        timestamp,
        day,
        account_type,
        category,
        kind,
        "",
        name,
        "",
        "",
        "",
        amount,
        fee,
        tax,
        currency,
        *original,
        description,
        "00000000-0000-0000-0000-000000000001",
        counterparty,
        iban,
        "",
        "5411",
    ]
    return ",".join(f'"{cell}"' for cell in cells) + "\n"


def parse(text):
    return FORMAT.parse(text.encode("utf-8"))


def problem_lines(text):
    with pytest.raises(InvalidStatementError) as error:
        parse(text)
    return [problem.line for problem in error.value.problems]


def test_format_is_discovered():
    assert FORMAT in available_formats()


def test_parses_card_payment():
    assert parse(HEADER + row()).transactions == (
        StatementTransaction(
            booking_date=date(2026, 8, 2),
            value_date=date(2026, 8, 2),
            amount=Decimal("-12.50"),
            counterparty="BAECKEREI BEISPIEL",
            counterparty_iban="",
            purpose="BAECKEREI BEISPIEL",
            booking_text="CARD_TRANSACTION",
        ),
    )


def test_transfer_names_the_counterparty_and_its_iban():
    transfer = row(
        "TRANSFER_INSTANT_INBOUND",
        name="Erika Beispiel",
        amount="50.000000",
        description="Miete Anteil",
        counterparty="Erika Beispiel",
        iban="DE00TEST",
    )
    (transaction,) = parse(HEADER + transfer).transactions
    assert (transaction.counterparty, transaction.counterparty_iban) == (
        "Erika Beispiel",
        "DE00TEST",
    )
    assert transaction.amount == Decimal("50.00")


def test_uses_the_local_date_and_not_the_utc_time():
    late = row(day="2026-08-01", timestamp="2026-07-31T22:48:22.279452Z")
    assert parse(HEADER + late).transactions[0].booking_date == date(2026, 8, 1)


def test_payment_abroad_is_booked_in_euros():
    abroad = row(
        "CARD_TRANSACTION_INTERNATIONAL", original=("-10.000000", "GBP", "1.17")
    )
    assert parse(HEADER + abroad).transactions[0].amount == Decimal("-12.50")


def test_has_no_balance_and_no_account_iban():
    statement = parse(HEADER + row())
    assert statement.closing_balance is None
    assert statement.account_iban == ""


def test_keeps_identical_transactions():
    assert len(parse(HEADER + row() + row()).transactions) == 2


def test_reports_all_invalid_rows_with_their_line():
    text = (
        HEADER
        + row()
        + row(currency="USD")
        + row(amount="-12.505000")
        + row(amount="12,50")
        + row(day="02.08.2026")
        + row(fee="-1.000000")
        + row(tax="0.000000")
        + row(day="20260802")
        + row(account_type="SECURITIES")
        + row(category="CORPORATE_ACTION")
        + row(category="TRADING", kind="BUY")
        + '"zu","kurz"\n'
    )
    assert problem_lines(text) == [3, 4, 5, 6, 7, 9, 10, 11, 13]


def test_rejects_other_files():
    assert problem_lines("Buchungstag;Betrag\n") == [None]
