from datetime import date
from decimal import Decimal

import pytest

from finance_dashboard.backend.adapters.formats import available_formats
from finance_dashboard.backend.adapters.formats import gls_bank
from finance_dashboard.backend.adapters.formats.gls_bank_category import FORMAT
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
    "Verwendungszweck;Betrag;Waehrung;Saldo nach Buchung;Bemerkung;Kategorie;"
    "Gekennzeichneter Umsatz;Glaeubiger ID;Mandatsreferenz\n"
)


def row(day="03.12.2026", amount="-184,00", balance="878,19", category="Studium"):
    return (
        f"Testkonto;DE00OWN;TESTBIC;Testbank;{day};{day};Beispiel-Universität;"
        f"DE00TEST;TESTBIC;Überweisungsauftrag;Beitrag Wintersemester;{amount};EUR;"
        f"{balance};;{category};;;\n"
    )


def parse(text):
    return FORMAT.parse(text.replace("\n", "\r\n").encode("utf-8-sig"))


def test_format_is_discovered():
    assert FORMAT in available_formats()


@pytest.mark.parametrize("category", ["Studium", ""])
def test_parses_transaction_and_ignores_the_bank_category(category):
    statement = parse(HEADER + row(category=category))
    assert statement.transactions == (
        StatementTransaction(
            booking_date=date(2026, 12, 3),
            value_date=date(2026, 12, 3),
            amount=Decimal("-184.00"),
            counterparty="Beispiel-Universität",
            counterparty_iban="DE00TEST",
            purpose="Beitrag Wintersemester",
            booking_text="Überweisungsauftrag",
            creditor_id="",
        ),
    )
    assert statement.account_iban == "DE00OWN"
    assert statement.closing_balance == Balance(Decimal("878.19"), date(2026, 12, 3))


def test_reports_invalid_rows():
    with pytest.raises(InvalidStatementError) as error:
        parse(HEADER + row() + row(amount="12.50"))
    assert [problem.line for problem in error.value.problems] == [3]


def test_layouts_do_not_accept_each_other():
    with pytest.raises(InvalidStatementError):
        gls_bank.FORMAT.parse(HEADER.encode("utf-8"))
    old_header = HEADER.replace("Kategorie;", "")
    with pytest.raises(InvalidStatementError):
        FORMAT.parse(old_header.encode("utf-8"))
