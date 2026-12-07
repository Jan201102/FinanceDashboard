from datetime import date
from decimal import Decimal

import pytest
from fakes import InMemoryRepository, details, transaction

from finance_dashboard.backend.adapters.formats.gls_bank import FORMAT
from finance_dashboard.backend.application.account_service import AccountSummary
from finance_dashboard.backend.application.envelope_service import EnvelopeDetails
from finance_dashboard.backend.application.import_service import (
    ImportPreview,
    ImportService,
    PreviewRow,
)
from finance_dashboard.backend.domain.accounts import Account
from finance_dashboard.backend.domain.analysis import (
    Contribution,
    MainTotal,
    PartTotal,
    Period,
    Side,
)
from finance_dashboard.backend.domain.categories import Category
from finance_dashboard.backend.domain.envelopes import Envelope, EnvelopeStatus
from finance_dashboard.backend.domain.ledger import EntryKind, create_ledger
from finance_dashboard.backend.domain.refunds import PurchaseCandidate
from finance_dashboard.backend.domain.sharing import Debt, Person
from finance_dashboard.backend.domain.statements import Balance, Statement
from finance_dashboard.frontend.design.formatting import format_amount
from finance_dashboard.frontend.presenters.accounts import (
    ACCOUNT_COLUMNS,
    delete_consequence,
)
from finance_dashboard.frontend.presenters.analysis import (
    SIDE_TEXTS,
    contribution_kind,
    contribution_title,
    PartRow,
    part_columns,
    share_columns,
    create_overview,
    part_rows,
    period_name,
)
from finance_dashboard.frontend.presenters.categories import (
    category_choices,
)
from finance_dashboard.frontend.presenters.categories import (
    delete_consequence as category_delete_consequence,
    color_slots,
)
from finance_dashboard.frontend.presenters.columns import CategoryMark, Column
from finance_dashboard.frontend.presenters.envelopes import (
    category_options,
    month_totals,
)
from finance_dashboard.frontend.presenters.formatting import (
    format_input_amount,
    parse_amount,
)
from finance_dashboard.frontend.presenters.imports import PreviewResult, load_preview
from finance_dashboard.frontend.presenters.refunds import create_candidate_rows
from finance_dashboard.frontend.presenters.sharing import debt_summary, share_sum_text
from finance_dashboard.frontend.presenters.transactions import (
    KIND_NAMES,
    TRANSACTION_COLUMNS,
    booked_in,
    create_rows,
    describe_category,
    settlement_text,
)

HOME = Category("home", "Wohnen")
RENT = Category("rent", "Miete", "home")


def create_import_service(accounts):
    return ImportService(
        [], accounts, InMemoryRepository(), InMemoryRepository(), lambda: None
    )


def texts(columns, row):
    return {column.title: column.text(row) for column in columns}


@pytest.mark.parametrize("amount", ["-1234567.80", "0", "12.05"])
def test_formatted_amount_can_be_entered(amount):
    assert parse_amount(format_amount(Decimal(amount))) == Decimal(amount)


@pytest.mark.parametrize("text", ["-1234,5", "−1.234,50 €", " -1234,50€ "])
def test_accepts_different_ways_to_enter_an_amount(text):
    assert parse_amount(text) == Decimal("-1234.50")


@pytest.mark.parametrize("text", ["", "12.50", "1,234", "1.23,00", "abc", "NaN", "--1"])
def test_invalid_amount(text):
    assert parse_amount(text) is None


def test_transaction_row():
    entries = create_ledger(
        [transaction("t1", purpose="Zeile 1\nZeile 2"), transaction("t2", "gone")],
        {"t2"},
        {"t1": "rent"},
        {},
    )
    first, second = create_rows(entries, [Account("giro", "Girokonto")], [HOME, RENT])
    shown = texts(TRANSACTION_COLUMNS, first)
    assert shown["Buchungstag"] == "15.08.2025"
    assert shown["Konto"] == "Girokonto"
    assert shown["Verwendungszweck"] == "Zeile 1 Zeile 2"
    assert shown["Betrag"] == format_amount(Decimal("-10"))
    assert shown["Art"] == "Ausgabe"
    assert shown["Kategorie"] == "Wohnen › Miete"
    assert texts(TRANSACTION_COLUMNS, second)["Konto"] == "Unbekanntes Konto"
    assert texts(TRANSACTION_COLUMNS, second)["Art"] == "Umbuchung"
    assert texts(TRANSACTION_COLUMNS, second)["Kategorie"] == ""


def test_transaction_without_category():
    entries = create_ledger([transaction("t1")], set(), {}, {})
    (row,) = create_rows(entries, [], [HOME])
    assert row.category_name == "Nicht zugeordnet"


def test_categories_are_sorted_with_subcategories_below_their_main():
    food = Category("food", "Ernährung")
    heating = Category("heating", "Heizung", "home")
    choices = category_choices([HOME, RENT, food, heating])
    assert [choice.full_name for choice in choices] == [
        "Ernährung",
        "Wohnen",
        "Wohnen › Heizung",
        "Wohnen › Miete",
    ]


def test_every_kind_has_a_name():
    assert set(KIND_NAMES) == set(EntryKind)


def test_umlauts_are_sorted_with_their_base_letter():
    column = Column("Name", str, 100)
    names = ["Zoo", "Ähre", "Bär", "Apfel"]
    assert sorted(names, key=column.key) == ["Apfel", "Ähre", "Bär", "Zoo"]


def test_subcategories_have_the_color_of_their_main():
    home = Category("home", "Wohnen", color_slot=5)
    assert color_slots([home, RENT]) == {"home": 5, "rent": 5}


def test_account_columns_with_and_without_balance():
    account = Account("giro", "Girokonto")
    known = AccountSummary(account, Balance(Decimal("-5"), date(2025, 8, 15)), 1)
    unknown = AccountSummary(account, None, 0)
    assert texts(ACCOUNT_COLUMNS, known)["Kontostand"] == format_amount(Decimal("-5"))
    assert texts(ACCOUNT_COLUMNS, unknown)["Kontostand"] == "unbekannt"
    for column in ACCOUNT_COLUMNS:
        sorted([known, unknown], key=column.key)
    assert "auch 1 Umsatz mit" in delete_consequence(known)


def test_preview_summary_counts_new_and_existing():
    rows = (PreviewRow(details(), False), PreviewRow(details(), True))
    preview = ImportPreview("giro", Statement((), None), rows, None)
    assert PreviewResult(preview).summary == (
        "Neu: 1 Umsatz. Bereits vorhanden: 1 Umsatz."
    )


@pytest.mark.parametrize("exists", [True, False])
def test_unusable_file_is_a_problem_and_not_an_exception(tmp_path, exists):
    path = tmp_path / "export.csv"
    if exists:
        path.write_text("Datum;Betrag\n")
    accounts = InMemoryRepository(Account("giro", "Girokonto"))
    service = create_import_service(accounts)
    result = load_preview(service, path, FORMAT, "giro")
    assert result.preview is None
    assert len(result.problems) == 1


def test_damaged_storage_is_a_problem(tmp_path):
    path = tmp_path / "export.csv"
    path.write_text("")
    accounts = InMemoryRepository()
    accounts.is_damaged = True

    class EmptyFormat:
        name = "Leer"

        def parse(self, content):
            return Statement((), None)

    service = create_import_service(accounts)
    (problem,) = load_preview(service, path, EmptyFormat(), "giro").problems
    assert "Beschädigt" in problem.reason


def test_overview_draws_only_positive_shares_and_sorts_them():
    fun = Category("fun", "Konsum", color_slot=2)
    spending = [
        MainTotal(HOME, Decimal("50"), ()),
        MainTotal(fun, Decimal("-20"), ()),
        MainTotal(None, Decimal("80"), ()),
    ]
    overview = create_overview(spending)
    assert [(s.key, s.name) for s in overview.shares] == [
        (None, "Nicht zugeordnet"),
        ("home", "Wohnen"),
    ]
    assert [s.name for s in overview.not_drawn] == ["Konsum"]
    assert overview.total == Decimal("110")


def test_parts_name_the_spending_without_subcategory():
    spending = MainTotal(
        HOME,
        Decimal("850"),
        (PartTotal(HOME, Decimal("50")), PartTotal(RENT, Decimal("800"))),
    )
    assert part_rows(spending) == [
        PartRow("Miete", Decimal("800"), "rent"),
        PartRow("Ohne Unterkategorie", Decimal("50"), "home"),
    ]


def test_shares_carry_their_parts_for_the_outer_ring():
    spending = [
        MainTotal(
            HOME,
            Decimal("850"),
            (PartTotal(HOME, Decimal("50")), PartTotal(RENT, Decimal("800"))),
        ),
        MainTotal(None, Decimal("10"), ()),
    ]
    home, unassigned = create_overview(spending).shares
    assert home.parts == tuple(part_rows(spending[0]))
    assert unassigned.parts == ()


def test_period_names():
    assert period_name(Period(2025, 3)) == "März 2025"
    assert period_name(Period(2025)) == "2025"
    assert period_name(Period(2025, quarter=3)) == "3. Quartal 2025"


def test_refund_of_an_unassigned_purchase_shows_as_unassigned():
    entries = create_ledger(
        [transaction("buy"), transaction("back", amount="5.00")],
        set(),
        {},
        {"back": [("buy", Decimal("5.00"))]},
    )
    rows = create_rows(entries, [], [])
    assert [(r.category_name, r.mark) for r in rows] == [
        ("Nicht zugeordnet", CategoryMark(None)),
        ("Nicht zugeordnet", CategoryMark(None)),
    ]


def test_refund_of_purchases_in_several_categories_says_so():
    entries = create_ledger(
        [
            transaction("pharmacy", amount="-20.00"),
            transaction("doctor", amount="-30.00"),
            transaction("insurance", amount="50.00"),
        ],
        set(),
        {"pharmacy": "rent", "doctor": "home"},
        {"insurance": [("pharmacy", Decimal("20.00")), ("doctor", Decimal("30.00"))]},
    )
    rows = create_rows(entries, [], [HOME, RENT])
    assert (rows[2].category_name, rows[2].mark) == ("Mehrere Kategorien", None)


def test_envelope_options_show_categories_of_other_envelopes():
    food = Category("food", "Lebenshaltung", color_slot=1)
    envelopes = [
        EnvelopeDetails(Envelope("e1", "Wohnen", Decimal("900")), frozenset({"rent"})),
        EnvelopeDetails(Envelope("e2", "Essen", Decimal("300")), frozenset({"food"})),
    ]
    options = category_options([HOME, RENT, food], envelopes, edited_id="e2")
    assert [(o.name, o.is_subcategory, o.other_envelope) for o in options] == [
        ("Lebenshaltung", False, None),
        ("Wohnen", False, None),
        ("Miete", True, "Wohnen"),
    ]


def test_month_totals_and_budget_format():
    statuses = [
        EnvelopeStatus(Envelope("e1", "A", Decimal("100")), Decimal("150")),
        EnvelopeStatus(Envelope("e2", "B", Decimal("1234.5")), Decimal("34.5")),
    ]
    totals = month_totals(statuses)
    assert (totals.budget, totals.spent, totals.left, totals.overspent) == (
        Decimal("1334.5"),
        Decimal("184.5"),
        Decimal("1200.0"),
        Decimal("50"),
    )
    assert format_input_amount(Decimal("1234.5")) == "1.234,50"
    assert parse_amount(format_input_amount(Decimal("1234.5"))) == Decimal("1234.50")


def test_transaction_list_shows_a_refund_where_it_was_booked():
    entries = create_ledger(
        [transaction("buy", "card"), transaction("back", "giro", amount="5.00")],
        set(),
        {},
        {"back": [("buy", Decimal("5.00"))]},
    )
    assert [e.transaction.id for e in booked_in(entries, {"giro"})] == ["back"]
    assert [e.account_id for e in entries] == ["card", "card"]
    assert len(booked_in(entries, None)) == 2


def test_category_deletion_names_affected_envelopes():
    assert category_delete_consequence(0, []) == (
        "Die Umsätze bleiben erhalten, sind danach aber nicht mehr zugeordnet."
    )
    text = category_delete_consequence(2, ["Wohnen"])
    assert text.startswith("Die 2 Unterkategorien werden ebenfalls gelöscht.")
    assert text.endswith("Der Umschlag „Wohnen“ zählt sie dann nicht mehr.")


def test_category_deletion_names_several_envelopes():
    assert category_delete_consequence(0, ["A", "B"]).endswith(
        "Die Umschläge „A“, „B“ zählen sie dann nicht mehr."
    )


def test_shared_expense_shows_its_own_part():
    entries = create_ledger(
        [transaction("dinner", amount="-90.00"), transaction("rent", amount="-5.00")],
        set(),
        {},
        {},
        own_amounts={"dinner": Decimal("-30.00")},
    )
    shared, normal = create_rows(entries, [], [])
    assert texts(TRANSACTION_COLUMNS, shared)["Art"] == "Ausgabe (geteilt)"
    assert texts(TRANSACTION_COLUMNS, shared)["Eigener Anteil"] == format_amount(
        Decimal("-30")
    )
    assert texts(TRANSACTION_COLUMNS, normal)["Eigener Anteil"] == ""


def test_share_sum_says_what_is_missing():
    total = Decimal("90")
    assert "ganze Betrag" in share_sum_text({"a": Decimal("90")}, total)
    assert "fehlen" in share_sum_text({"a": Decimal("80")}, total)
    assert "zu viel" in share_sum_text({"a": Decimal("100")}, total)
    assert "Gib für jede" in share_sum_text({"a": None}, total)


def test_debt_summary():
    erika = Person("p1", "g1", "Erika")
    assert debt_summary([Debt(erika, Decimal("30"), Decimal("0"), Decimal("0"))]) == (
        f"Insgesamt schulden sie dir {format_amount(Decimal('30'))}."
    )
    assert debt_summary([Debt(erika, Decimal("0"), Decimal("0"), Decimal("0"))]) == (
        "Niemand schuldet dir etwas."
    )


def test_debts_and_overpayments_do_not_cancel_out():
    erika, max_ = Person("p1", "g1", "Erika"), Person("p2", "g1", "Max")
    summary = debt_summary(
        [
            Debt(erika, Decimal("10"), Decimal("0"), Decimal("0")),
            Debt(max_, Decimal("0"), Decimal("0"), Decimal("10")),
        ]
    )
    assert "schulden sie dir" in summary
    assert "zu viel" in summary


def test_candidates_show_the_category_of_their_purchase():
    entries = create_ledger(
        [transaction("rent", amount="-800.00"), transaction("open", amount="-5.00")],
        set(),
        {"rent": "rent"},
        {},
    )
    candidates = [PurchaseCandidate(entry, Decimal(1)) for entry in entries]
    rows = create_candidate_rows(candidates, [HOME, RENT])
    assert [(r.id, r.category_name) for r in rows] == [
        ("rent", "Wohnen › Miete"),
        ("open", "Nicht zugeordnet"),
    ]


def test_contribution_names_its_kind_and_the_purchase_of_a_refund():
    entries = create_ledger(
        [
            transaction("buy", amount="-60.00", day=10, month=7),
            transaction("back", amount="25.00", day=12),
            transaction("dinner", amount="-90.00"),
        ],
        set(),
        {"buy": "rent"},
        {"back": [("buy", Decimal("25.00"))]},
        own_amounts={"dinner": Decimal("-30.00")},
    )
    buy, back, dinner = entries
    assert contribution_kind(Contribution(buy, Decimal(60), (date(2025, 7, 10),))) == (
        "Ausgabe"
    )
    assert contribution_kind(
        Contribution(dinner, Decimal(30), (date(2025, 8, 15),))
    ) == ("Ausgabe (geteilt)")
    assert contribution_kind(
        Contribution(back, Decimal(-25), (date(2025, 7, 10),))
    ) == ("Erstattung für Kauf vom 10.07.2025")
    two_days = (date(2025, 7, 10), date(2025, 7, 20))
    assert contribution_kind(Contribution(back, Decimal(-25), two_days)) == (
        "Erstattung für 2 Käufe"
    )
    assert contribution_title("Miete", Period(2025), Decimal("35")) == (
        "Miete im Zeitraum 2025: 35,00 €"
    )


def test_deduction_counts_on_its_own_day_for_all_its_incomes():
    entries = create_ledger(
        [
            transaction("salary", amount="2500.00", day=1),
            transaction("extra", amount="100.00", day=2),
            transaction("payback", amount="-90.00", day=20),
        ],
        set(),
        {"salary": "income", "extra": "income"},
        {},
        deductions={
            "payback": [("salary", Decimal("60.00")), ("extra", Decimal("30.00"))]
        },
    )
    payback = entries[2]
    days = (date(2025, 8, 20), date(2025, 8, 20))
    assert contribution_kind(Contribution(payback, Decimal(-90), days)) == "Abzug"


def test_income_texts_name_income_and_deductions():
    texts = SIDE_TEXTS[Side.INCOME]
    assert texts.tab == "Einnahmen"
    assert texts.linked_kind is EntryKind.DEDUCTION
    assert share_columns(texts.amount_header)[1].title == "Einnahmen"
    assert part_columns(texts.amount_header)[1].title == "Einnahmen"
    assert SIDE_TEXTS[Side.SPENDING].linked_kind is EntryKind.REFUND


def test_deduction_has_no_category_of_its_own_in_lists():
    entries = create_ledger(
        [
            transaction("salary", amount="2500.00", day=1),
            transaction("extra", amount="100.00", day=2),
            transaction("payback", amount="-90.00", day=20),
        ],
        set(),
        {"salary": "home", "extra": "rent"},
        {},
        deductions={
            "payback": [("salary", Decimal("60.00")), ("extra", Decimal("30.00"))]
        },
    )
    choices = {c.id: c for c in category_choices([HOME, RENT])}
    assert describe_category(entries[2], choices) == ("", None)


def test_refund_shows_the_settlement_dates_of_its_purchases():
    entries = create_ledger(
        [
            transaction("buy", amount="-60.00", day=10, month=7),
            transaction("other", amount="-40.00", day=12, month=7),
            transaction("back", amount="25.00", day=12),
            transaction("both-back", amount="30.00", day=13),
        ],
        set(),
        {},
        {
            "back": [("buy", Decimal("25.00"))],
            "both-back": [("buy", Decimal("10.00")), ("other", Decimal("20.00"))],
        },
        settlement_dates={"buy": date(2025, 6, 30), "back": date(2025, 9, 1)},
    )
    texts = {e.transaction.id: settlement_text(e) for e in entries}
    assert texts == {
        "buy": "30.06.2025",
        "other": "12.07.2025",
        "back": "30.06.2025",
        "both-back": "Mehrere Tage",
    }
