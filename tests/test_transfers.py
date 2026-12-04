import pytest
from fakes import transaction

from finance_dashboard.backend.domain.accounts import Account
from finance_dashboard.backend.domain.transfers import (
    TransferCorrection,
    find_transfers,
)

GIRO = Account("giro", "Girokonto", "DE00GIRO")
SAVINGS = Account("savings", "Tagesgeld", "DE00SAVINGS")
CARD = Account("card", "Kreditkarte")


def test_payment_to_own_iban_is_a_transfer():
    transactions = [
        transaction("to-own", iban="de00 savings"),
        transaction("to-other", iban="DE00OTHER"),
        transaction("to-itself", iban="DE00GIRO"),
        transaction("without-iban"),
    ]
    assert find_transfers([GIRO, SAVINGS], transactions, []) == {"to-own"}


def test_account_added_later_is_recognized():
    transactions = [transaction("t", iban="DE00SAVINGS")]
    assert find_transfers([GIRO], transactions, []) == set()
    assert find_transfers([GIRO, SAVINGS], transactions, []) == {"t"}


@pytest.mark.parametrize(
    ("incoming", "is_transfer"),
    [
        ({"day": 20}, True),
        ({"day": 10}, True),
        ({"day": 21}, False),
        ({"amount": "10.01"}, False),
        ({"account_id": "giro"}, False),
        ({"account_id": "savings"}, False),
    ],
)
def test_opposite_bookings_need_an_account_without_iban(incoming, is_transfer):
    transactions = [
        transaction("out"),
        transaction("in", **{"account_id": "card", "amount": "10.00"} | incoming),
    ]
    found = find_transfers([GIRO, SAVINGS, CARD], transactions, [])
    assert found == ({"out", "in"} if is_transfer else set())


def test_each_transaction_is_paired_once_with_the_closest():
    transactions = [
        transaction("far", day=12),
        transaction("close", day=14),
        transaction("in", account_id="card", amount="10.00", day=15),
    ]
    assert find_transfers([GIRO, CARD], transactions, []) == {"close", "in"}


def test_transfer_found_by_iban_is_not_paired_again():
    transactions = [
        transaction("to-savings", iban="DE00SAVINGS"),
        transaction("card-refund", account_id="card", amount="10.00"),
    ]
    found = find_transfers([GIRO, SAVINGS, CARD], transactions, [])
    assert found == {"to-savings"}


def test_correction_overrides_detection():
    transactions = [
        transaction("to-own", iban="DE00SAVINGS"),
        transaction("missed"),
    ]
    corrections = [
        TransferCorrection("to-own", False),
        TransferCorrection("missed", True),
        TransferCorrection("deleted", True),
    ]
    assert find_transfers([GIRO, SAVINGS], transactions, corrections) == {"missed"}


def test_excluding_one_side_of_a_pair_also_frees_the_other():
    transactions = [
        transaction("out"),
        transaction("in", account_id="card", amount="10.00"),
    ]
    corrections = [TransferCorrection("out", False)]
    assert find_transfers([GIRO, CARD], transactions, corrections) == set()


def test_other_side_of_a_transfer_is_found_if_the_card_names_the_iban():
    transactions = [
        transaction("out", iban="DE00CARDBANK"),
        transaction("in", account_id="card", amount="10.00", iban="DE00GIRO"),
    ]
    assert find_transfers([GIRO, CARD], transactions, []) == {"out", "in"}


def test_other_side_of_a_transfer_is_found_without_its_iban():
    transactions = [
        transaction("out", iban="DE00SAVINGS"),
        transaction("in", account_id="savings", amount="10.00"),
        transaction("later", account_id="savings", amount="10.00", day=17),
        transaction("other", account_id="savings", amount="10.00", iban="DE00OTHER"),
    ]
    assert find_transfers([GIRO, SAVINGS], transactions, []) == {"out", "in"}


def test_transfer_with_both_ibans_marks_no_third_transaction():
    transactions = [
        transaction("out", iban="DE00SAVINGS"),
        transaction(
            "in", account_id="savings", amount="10.00", day=17, iban="DE00GIRO"
        ),
        transaction("gift", account_id="savings", amount="10.00"),
    ]
    assert find_transfers([GIRO, SAVINGS], transactions, []) == {"out", "in"}


def test_transfer_is_not_matched_with_one_from_another_account():
    transactions = [
        transaction("to-savings", iban="DE00SAVINGS"),
        transaction("to-card", iban="DE00CARDBANK"),
        transaction("card-in", account_id="card", amount="10.00", iban="DE00GIRO"),
    ]
    found = find_transfers([GIRO, SAVINGS, CARD], transactions, [])
    assert found == {"to-savings", "to-card", "card-in"}
