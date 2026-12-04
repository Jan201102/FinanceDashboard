from datetime import date
from decimal import Decimal

import pytest

from finance_dashboard.backend.adapters.formats import available_formats
from finance_dashboard.backend.adapters.formats.gls_bank_2021 import FORMAT
from finance_dashboard.backend.domain.statements import (
    Balance,
    InvalidStatementError,
    StatementTransaction,
)

# All names, account numbers and amounts are made up.
HEADER = """"GLS Bank"

"Umsatzanzeige"

"BLZ:";"00000000";;"Datum:";"05.12.2021"
"Konto:";"1234567890";;"Uhrzeit:";"12:00:00"
"Abfrage von:";"Erika Müller";;"Kontoinhaber:";"Erika Müller"

"Zeitraum:";;"von:";"07.11.2021";"bis:";
"Betrag in EUR:";;"von:";" ";"bis:";" "
"Sortiert nach:";"Buchungstag";"absteigend"

"Buchungstag";"Valuta";"Auftraggeber/Zahlungsempfänger";"Empfänger/Zahlungspflichtiger";"Konto-Nr.";"IBAN";"BLZ";"BIC";"Vorgang/Verwendungszweck";"Kundenreferenz";"Währung";"Umsatz";" "
"""
FIRST_ROW_LINE = HEADER.count("\n") + 1
BALANCES = """
"07.11.2021";;;;;;;;;"Anfangssaldo";"EUR";"100,00";"H"
"05.12.2021";;;;;;;;;"Endsaldo";"EUR";"1.322,06";"H"
"""


def row(day="03.12.2021", currency="EUR", amount="12,50", sign="S", purpose="Einkauf"):
    return (
        f'"{day}";"04.12.2021";"Erika Müller";"Bäckerei Beispiel";"";"DE00TEST";"";'
        f'"TESTBIC";"{purpose}";"";"{currency}";"{amount}";"{sign}"\n'
    )


def parse(text):
    return FORMAT.parse(text.replace("\n", "\r\n").encode("cp1252"))


def problems(text):
    with pytest.raises(InvalidStatementError) as error:
        parse(text)
    return error.value.problems


def test_format_is_discovered():
    assert FORMAT in available_formats()


def test_parses_transaction():
    assert parse(HEADER + row()).transactions == (
        StatementTransaction(
            booking_date=date(2021, 12, 3),
            value_date=date(2021, 12, 4),
            amount=Decimal("-12.50"),
            counterparty="Bäckerei Beispiel",
            counterparty_iban="DE00TEST",
            purpose="Einkauf",
        ),
    )


def test_parses_income_with_thousands_separator():
    statement = parse(HEADER + row(amount="1.234.567,89", sign="H"))
    assert statement.transactions[0].amount == Decimal("1234567.89")


def test_reads_closing_balance_and_does_not_import_balances_as_transactions():
    statement = parse(HEADER + row() + BALANCES)
    assert len(statement.transactions) == 1
    assert statement.closing_balance == Balance(Decimal("1322.06"), date(2021, 12, 5))


def test_file_without_transactions_or_balance_is_valid():
    statement = parse(HEADER)
    assert statement.transactions == ()
    assert statement.closing_balance is None


def test_keeps_identical_transactions():
    assert len(parse(HEADER + row() + row()).transactions) == 2


def test_reports_all_invalid_rows_with_their_line():
    text = (
        HEADER + row(purpose="Zeile 1\nZeile 2") + row(day="31.02.2021") + row(sign="")
    )
    assert [p.line for p in problems(text)] == [FIRST_ROW_LINE + 2, FIRST_ROW_LINE + 3]


@pytest.mark.parametrize(
    "invalid_row",
    [
        row(currency="USD"),
        row(amount="12.50"),
        row(amount="-12,50"),
        row(amount=""),
        '"03.12.2021";"zu kurz"\n',
        '"03.12.2021;nicht geschlossen\n',
    ],
)
def test_rejects_invalid_row(invalid_row):
    assert [p.line for p in problems(HEADER + row() + invalid_row)] == [
        FIRST_ROW_LINE + 1
    ]


@pytest.mark.parametrize("content", [b"", b"Datum;Betrag\n", HEADER.encode("utf-8")])
def test_rejects_other_files(content):
    with pytest.raises(InvalidStatementError) as error:
        FORMAT.parse(content)
    assert error.value.problems[0].line is None
