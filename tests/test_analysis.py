from datetime import date
from decimal import Decimal

import pytest
from fakes import InMemoryRepository, transaction

from finance_dashboard.backend.application.analysis_service import AnalysisService
from finance_dashboard.backend.application.ledger_service import LedgerService
from finance_dashboard.backend.domain.accounts import Account
from finance_dashboard.backend.domain.analysis import (
    Contribution,
    MainSpending,
    PartSpending,
    Period,
)
from finance_dashboard.backend.domain.categories import Assignment, Category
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
    ],
)
def test_period_moves(period, previous, following):
    assert (period.previous(), period.next()) == (previous, following)


def test_period_contains_its_days():
    day = date(2025, 8, 15)
    assert Period.containing(day, whole_year=False) == Period(2025, 8)
    assert Period.containing(day, whole_year=True) == Period(2025)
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
    )
    return AnalysisService(ledger, categories)


def test_spending_per_main_category_with_refunds(service):
    assert service.spending(Period(2025, 8), {"giro"}) == [
        MainSpending(
            HOME,
            Decimal("850.00"),
            (
                PartSpending(HOME, Decimal("50.00")),
                PartSpending(RENT, Decimal("800.00")),
            ),
        ),
        # The shoes were refunded completely in the same month.
        MainSpending(FUN, Decimal("0.00"), (PartSpending(FUN, Decimal("0.00")),)),
        MainSpending(None, Decimal("12.50"), ()),
    ]


def test_refund_lowers_the_month_of_its_purchase(service):
    # The TV from July was partly refunded in August.
    assert service.spending(Period(2025, 7), {"giro"}) == [
        MainSpending(FUN, Decimal("200.00"), (PartSpending(FUN, Decimal("200.00")),)),
    ]


def test_income_is_no_spending_and_all_accounts_count(service):
    spending = {
        s.main.name if s.main else None: s.amount
        for s in service.spending(Period(2025))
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


def test_latest_booking_date(service):
    assert service.latest_booking_date() == date(2025, 9, 1)


def counted(contributions):
    return [(c.entry.transaction.id, c.amount) for c in contributions]


def test_contributions_make_up_the_spending_of_a_category(service):
    august = service.contributions(Period(2025, 8), "fun", {"giro"})
    assert counted(august) == [
        ("shoes-back", Decimal("-60.00")),
        ("shoes", Decimal("60.00")),
    ]
    for period in (Period(2025, 7), Period(2025, 8), Period(2025)):
        for main in service.spending(period):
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
