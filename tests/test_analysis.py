from datetime import date
from decimal import Decimal

import pytest
from fakes import InMemoryRepository, transaction

from finance_dashboard.backend.application.analysis_service import AnalysisService
from finance_dashboard.backend.application.ledger_service import LedgerService
from finance_dashboard.backend.domain.accounts import Account
from finance_dashboard.backend.domain.analysis import (
    Contribution,
    MainTotal,
    PartTotal,
    Period,
    Side,
    Unit,
)
from finance_dashboard.backend.domain.categories import Assignment, Category
from finance_dashboard.backend.domain.deductions import DeductionPart
from finance_dashboard.backend.domain.ledger import EntryKind, EntryPart, create_ledger
from finance_dashboard.backend.domain.refunds import RefundPart

HOME = Category("home", "Wohnen", color_slot=0)
RENT = Category("rent", "Miete", "home")
FUN = Category("fun", "Konsum", color_slot=1)
INCOME = Category("income", "Einkommen", color_slot=2)


@pytest.mark.parametrize(
    ("period", "previous", "following"),
    [
        (Period(2025, 1), Period(2024, 12), Period(2025, 2)),
        (Period(2025, 12), Period(2025, 11), Period(2026, 1)),
        (Period(2025), Period(2024), Period(2026)),
        (Period(2025, quarter=1), Period(2024, quarter=4), Period(2025, quarter=2)),
        (Period(2025, quarter=4), Period(2025, quarter=3), Period(2026, quarter=1)),
    ],
)
def test_period_moves(period, previous, following):
    assert (period.previous(), period.next()) == (previous, following)


def test_period_contains_its_days():
    day = date(2025, 8, 15)
    assert Period.containing(day) == Period(2025, 8)
    assert Period.containing(day, Unit.QUARTER) == Period(2025, quarter=3)
    assert Period.containing(day, Unit.YEAR) == Period(2025)
    assert Period(2025, quarter=3).contains(date(2025, 7, 1))
    assert Period(2025, quarter=3).contains(date(2025, 9, 30))
    assert not Period(2025, quarter=3).contains(date(2025, 10, 1))
    assert not Period(2025, quarter=3).contains(date(2025, 6, 30))
    assert Period(2025).contains(date(2025, 1, 1))
    assert not Period(2025, 8).contains(date(2025, 9, 1))
    assert not Period(2025, 8).contains(date(2024, 8, 1))


@pytest.fixture
def service():
    transactions = InMemoryRepository(
        transaction("rent", amount="-800.00", day=1),
        transaction("home", amount="-50.00", day=2),
        transaction("shoes", amount="-60.00", day=3),
        transaction("shoes-back", amount="60.00", day=20),
        transaction("salary", amount="2500.00", day=28),
        transaction("open", amount="-12.50", day=5),
        transaction("old-tv", amount="-300.00", day=10, month=7),
        transaction("tv-back", amount="100.00", day=6),
        transaction("other-account", "card", amount="-9.00", day=4),
        transaction("next-month", amount="-1.00", day=1, month=9),
    )
    assignments = InMemoryRepository(
        *(
            Assignment(id_, category_id, True)
            for id_, category_id in (
                ("rent", "rent"),
                ("home", "home"),
                ("shoes", "fun"),
                ("salary", "income"),
                ("old-tv", "fun"),
                ("other-account", "fun"),
            )
        )
    )
    refunds = InMemoryRepository(
        RefundPart("shoes-back", "shoes", None), RefundPart("tv-back", "old-tv", None)
    )
    categories = InMemoryRepository(HOME, RENT, FUN, INCOME)
    accounts = InMemoryRepository(Account("giro", "Giro"), Account("card", "Karte"))
    ledger = LedgerService(
        accounts,
        transactions,
        InMemoryRepository(),
        categories,
        assignments,
        refunds,
        InMemoryRepository(),
        InMemoryRepository(),
        InMemoryRepository(),
        InMemoryRepository(),
    )
    return AnalysisService(ledger, categories)


def test_spending_per_main_category_with_refunds(service):
    assert service.totals(Period(2025, 8), {"giro"}) == [
        MainTotal(
            HOME,
            Decimal("850.00"),
            (
                PartTotal(HOME, Decimal("50.00")),
                PartTotal(RENT, Decimal("800.00")),
            ),
        ),
        # The shoes were refunded completely in the same month.
        MainTotal(FUN, Decimal("0.00"), (PartTotal(FUN, Decimal("0.00")),)),
        MainTotal(None, Decimal("12.50"), ()),
    ]


def test_refund_lowers_the_month_of_its_purchase(service):
    # The TV from July was partly refunded in August.
    assert service.totals(Period(2025, 7), {"giro"}) == [
        MainTotal(FUN, Decimal("200.00"), (PartTotal(FUN, Decimal("200.00")),)),
    ]


def test_income_is_no_spending_and_all_accounts_count(service):
    spending = {
        s.main.name if s.main else None: s.amount for s in service.totals(Period(2025))
    }
    assert spending == {
        "Wohnen": Decimal("850.00"),
        "Konsum": Decimal("209.00"),
        None: Decimal("13.50"),
    }


@pytest.mark.parametrize(
    ("period", "account_ids", "income"),
    [
        # Refunds are no income.
        (Period(2025, 8), {"giro"}, Decimal("2500.00")),
        (Period(2025), None, Decimal("2500.00")),
        (Period(2025, 7), None, Decimal(0)),
        (Period(2025, 8), {"card"}, Decimal(0)),
    ],
)
def test_income_in_period_and_accounts(service, period, account_ids, income):
    assert service.income(period, account_ids) == income


def test_latest_date(service):
    assert service.latest_date() == date(2025, 9, 1)


def counted(contributions):
    return [(c.entry.transaction.id, c.amount) for c in contributions]


def test_contributions_make_up_the_spending_of_a_category(service):
    august = service.contributions(Period(2025, 8), "fun", {"giro"})
    assert counted(august) == [
        ("shoes-back", Decimal("-60.00")),
        ("shoes", Decimal("60.00")),
    ]
    for period in (Period(2025, 7), Period(2025, 8), Period(2025)):
        for main in service.totals(period):
            for part in main.parts:
                total = sum(
                    (c.amount for c in service.contributions(period, part.category.id)),
                    Decimal(0),
                )
                assert total == part.amount


def test_refund_of_an_earlier_purchase_counts_on_the_purchase_day(service):
    july = service.contributions(Period(2025, 7), "fun", {"giro"})
    assert counted(july) == [
        ("tv-back", Decimal("-100.00")),
        ("old-tv", Decimal("300.00")),
    ]
    assert isinstance(july[0], Contribution)
    assert july[0].count_days == (date(2025, 7, 10),)


def test_contributions_follow_the_accounts_and_list_unassigned(service):
    assert counted(service.contributions(Period(2025, 8), "fun", {"card"})) == [
        ("other-account", Decimal("9.00"))
    ]
    assert counted(service.contributions(Period(2025, 8), None, {"giro"})) == [
        ("open", Decimal("12.50"))
    ]
    assert service.contributions(Period(2025, 8), "income") == []


BONUS = Category("bonus", "Bonus", "income")


@pytest.fixture
def income_service():
    """Salary and bonus, reduced by one deduction of both, and a gift that a second
    deduction takes back completely."""
    transactions = InMemoryRepository(
        transaction("salary", amount="2500.00", day=1),
        transaction("bonus", amount="300.00", day=2),
        transaction("payback", amount="-100.00", day=20),
        transaction("gift", amount="50.00", day=3),
        transaction("gift-back", amount="-50.00", day=4),
        transaction("cashback", amount="20.00", day=5),
        transaction("card-income", "card", amount="10.00", day=6),
        transaction("shoes", amount="-60.00", day=7),
    )
    assignments = InMemoryRepository(
        *(
            Assignment(id_, category_id, True)
            for id_, category_id in (
                ("salary", "income"),
                ("bonus", "bonus"),
                ("gift", "fun"),
                ("card-income", "income"),
                ("shoes", "fun"),
            )
        )
    )
    deductions = InMemoryRepository(
        DeductionPart("payback", "salary", Decimal("60.00")),
        DeductionPart("payback", "bonus", Decimal("40.00")),
        DeductionPart("gift-back", "gift", Decimal("50.00")),
    )
    categories = InMemoryRepository(HOME, RENT, FUN, INCOME, BONUS)
    accounts = InMemoryRepository(Account("giro", "Giro"), Account("card", "Karte"))
    ledger = LedgerService(
        accounts,
        transactions,
        InMemoryRepository(),
        categories,
        assignments,
        InMemoryRepository(),
        InMemoryRepository(),
        InMemoryRepository(),
        deductions,
        InMemoryRepository(),
    )
    return AnalysisService(ledger, categories)


def test_income_per_category_is_reduced_by_deductions(income_service):
    totals = income_service.totals(Period(2025, 8), {"giro"}, Side.INCOME)
    assert totals == [
        MainTotal(FUN, Decimal("0.00"), (PartTotal(FUN, Decimal("0.00")),)),
        MainTotal(
            INCOME,
            Decimal("2700.00"),
            (
                PartTotal(INCOME, Decimal("2440.00")),
                PartTotal(BONUS, Decimal("260.00")),
            ),
        ),
        MainTotal(None, Decimal("20.00"), ()),
    ]
    total = sum((main.amount for main in totals), Decimal(0))
    assert total == income_service.income(Period(2025, 8), {"giro"})


def test_income_follows_the_accounts(income_service):
    assert income_service.totals(Period(2025, 8), {"card"}, Side.INCOME) == [
        MainTotal(INCOME, Decimal("10.00"), (PartTotal(INCOME, Decimal("10.00")),))
    ]


def test_spending_ignores_incomes_and_deductions(income_service):
    assert income_service.totals(Period(2025, 8)) == [
        MainTotal(FUN, Decimal("60.00"), (PartTotal(FUN, Decimal("60.00")),))
    ]


def test_contributions_make_up_the_income_of_a_category(income_service):
    period = Period(2025, 8)
    salary = income_service.contributions(period, "income", {"giro"}, Side.INCOME)
    assert counted(salary) == [
        ("payback", Decimal("-60.00")),
        ("salary", Decimal("2500.00")),
    ]
    assert salary[0].entry.kind is EntryKind.DEDUCTION
    for main in income_service.totals(period, side=Side.INCOME):
        for part in main.parts:
            contributions = income_service.contributions(
                period, part.category.id, side=Side.INCOME
            )
            assert sum((c.amount for c in contributions), Decimal(0)) == part.amount


def test_deduction_counts_for_the_category_and_account_of_each_income():
    transactions = [
        transaction("salary", "card", amount="2500.00", day=1),
        transaction("bonus", "card", amount="300.00", day=2),
        transaction("payback", amount="-100.00", day=20),
    ]
    entries = create_ledger(
        transactions,
        set(),
        {"salary": "income", "bonus": "bonus"},
        {},
        # The bonus part refers to a deleted income, so 30.00 stay unassigned.
        deductions={
            "payback": [
                ("salary", Decimal("70.00")),
                ("gone", Decimal("30.00")),
            ]
        },
    )
    payback = next(e for e in entries if e.transaction.id == "payback")
    day = date(2025, 8, 20)
    assert payback.kind is EntryKind.DEDUCTION
    assert payback.account_id == "card"
    # The rest stays with the account of the deduction itself.
    assert payback.parts == (
        EntryPart("income", "card", Decimal("-70.00"), day),
        EntryPart(None, "giro", Decimal("-30.00"), day),
    )
    assert payback.narrowed({"card"}).own_amount == Decimal("-70.00")
    assert payback.narrowed({"giro"}).own_amount == Decimal("-30.00")


def test_period_is_either_a_month_or_a_quarter():
    with pytest.raises(ValueError):
        Period(2025, 8, 3)


def test_quarter_adds_up_its_months(service):
    quarter = service.totals(Period(2025, quarter=3), {"giro"})
    months = [service.totals(Period(2025, m), {"giro"}) for m in (7, 8, 9)]
    by_key = {}
    for month in months:
        for main in month:
            by_key[main.main] = by_key.get(main.main, Decimal(0)) + main.amount
    assert {main.main: main.amount for main in quarter} == by_key


def test_deduction_with_incomes_in_two_accounts_is_narrowed_by_parts():
    """Linking forbids this, but stored data may contain it."""
    entries = create_ledger(
        [
            transaction("salary", "card", amount="2500.00", day=1),
            transaction("bonus", amount="300.00", day=2),
            transaction("payback", amount="-100.00", day=20),
        ],
        set(),
        {"salary": "income", "bonus": "bonus"},
        {},
        deductions={
            "payback": [("salary", Decimal("70.00")), ("bonus", Decimal("30.00"))]
        },
    )
    narrowed = entries[2].narrowed({"card"})
    assert narrowed.kind is EntryKind.DEDUCTION
    assert narrowed.own_amount == Decimal("-70.00")
    assert narrowed.category_ids == {"income"}


@pytest.mark.parametrize(
    "values", [{"month": 13}, {"month": 0}, {"quarter": 5}, {"quarter": 0}]
)
def test_period_rejects_invalid_months_and_quarters(values):
    with pytest.raises(ValueError):
        Period(2025, **values)


def test_unassigned_income_of_deductions_needs_no_assignment():
    """Only the rest of a deduction whose income is gone counts as unassigned."""
    transactions = InMemoryRepository(
        transaction("salary", amount="2500.00", day=1),
        transaction("payback", amount="-100.00", day=20),
    )
    categories = InMemoryRepository(INCOME)
    ledger = LedgerService(
        InMemoryRepository(Account("giro", "Giro")),
        transactions,
        InMemoryRepository(),
        categories,
        InMemoryRepository(Assignment("salary", "income", True)),
        InMemoryRepository(),
        InMemoryRepository(),
        InMemoryRepository(),
        InMemoryRepository(
            DeductionPart("payback", "salary", Decimal("60.00")),
            DeductionPart("payback", "gone", Decimal("40.00")),
        ),
        settlement_dates=InMemoryRepository(),
    )
    service = AnalysisService(ledger, categories)
    analysis = service.analysis(Period(2025, 8), side=Side.INCOME)
    assert analysis.totals[-1] == MainTotal(None, Decimal("-40.00"), ())
    assert not analysis.has_assignable_unassigned
    assert analysis.income == Decimal("2400.00")
    assert analysis.spending == Decimal(0)
