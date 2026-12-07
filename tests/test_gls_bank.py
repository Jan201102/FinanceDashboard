from datetime import date
from decimal import Decimal

import pytest

from finance_dashboard.backend.adapters.formats import available_formats
from finance_dashboard.backend.adapters.formats.gls_bank import FORMAT
from finance_dashboard.backend.domain.statements import (
    Balance,
    InvalidStatementError,
    StatementTransaction,
)

# All names, account numbers and amounts are made up.
HEADER = (
    "Bezeichnung Auftragskonto;IBAN Auftragskonto;BIC Auftragskonto;"
    "Bankname Auftragskonto;Buchungstag;Valutadatum;Name Zahlungsbeteiligter;"
    "IBAN Zahlungsbeteiligter;BIC (SWIFT-Code) Zahlungsbeteiligter;Buchungstext;"
    "Verwendungszweck;Betrag;Waehrung;Saldo nach Buchung;Bemerkung;"
    "Gekennzeichneter Umsatz;Glaeubiger ID;Mandatsreferenz\n"
)


def row(
    day="29.08.2025",
    amount="-12,50",
    currency="EUR",
    balance="100,00",
    account="DE00OWN",
):
    return (
        f"Testkonto;{account};TESTBIC;Testbank;{day};30.08.2025;Kartenbank AG;DE00TEST;"
        f"TESTBIC;Kartenverfügung;Bäckerei   Beispiel/BERLIN/DE;{amount};{currency};"
        f"{balance};;;DE00CREDITOR;123456\n"
    )


def parse(text, encoding="utf-8"):
    return FORMAT.parse(text.replace("\n", "\r\n").encode(encoding))


def problem_lines(text):
    with pytest.raises(InvalidStatementError) as error:
        parse(text)
    return [problem.line for problem in error.value.problems]


def test_format_is_discovered():
    assert FORMAT in available_formats()


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig"])
def test_parses_transaction(encoding):
    assert parse(HEADER + row(), encoding).transactions == (
        StatementTransaction(
            booking_date=date(2025, 8, 29),
            value_date=date(2025, 8, 30),
            amount=Decimal("-12.50"),
            counterparty="Kartenbank AG",
            counterparty_iban="DE00TEST",
            purpose="Bäckerei   Beispiel/BERLIN/DE",
            booking_text="Kartenverfügung",
            creditor_id="DE00CREDITOR",
        ),
    )


@pytest.mark.parametrize("amount", ["1234,56", "1.234,56"])
def test_parses_income(amount):
    statement = parse(HEADER + row(amount=amount))
    assert statement.transactions[0].amount == Decimal("1234.56")


def test_reads_account_iban():
    assert parse(HEADER + row()).account_iban == "DE00OWN"
    assert parse(HEADER).account_iban == ""


def test_closing_balance_is_the_first_row_if_newest_is_first():
    text = HEADER + row(balance="-5,00") + row(balance="7,50") + row("01.08.2025")
    assert parse(text).closing_balance == Balance(Decimal("-5.00"), date(2025, 8, 29))


def test_closing_balance_is_the_last_row_if_oldest_is_first():
    text = HEADER + row("01.08.2025") + row(balance="7,50")
    assert parse(text).closing_balance == Balance(Decimal("7.50"), date(2025, 8, 29))


def test_file_without_transactions_is_valid():
    statement = parse(HEADER)
    assert statement.transactions == ()
    assert statement.closing_balance is None


def test_keeps_identical_transactions():
    assert len(parse(HEADER + row() + row()).transactions) == 2


def test_reports_all_invalid_rows_with_their_line():
    text = (
        HEADER
        + row()
        + row(day="31.02.2025")
        + row(amount="12.50")
        + row(currency="USD")
        + row(balance="")
        + "zu;kurz\n"
    )
    assert problem_lines(text) == [3, 4, 5, 6, 7]


def test_rejects_several_accounts():
    assert problem_lines(HEADER + row() + row(account="DE00OTHER")) == [None]


def test_rejects_wrong_encoding():
    with pytest.raises(InvalidStatementError):
        parse(HEADER + row(), "cp1252")


def test_rejects_other_files():
    assert problem_lines("Datum;Betrag\n") == [None]
