from decimal import Decimal

import pytest
from fakes import InMemoryRepository, transaction

from finance_dashboard.backend.application.errors import InvalidInputError
from finance_dashboard.backend.application.ledger_service import LedgerService
from finance_dashboard.backend.application.sharing_service import SharingService
from finance_dashboard.backend.domain.accounts import Account
from finance_dashboard.backend.domain.ledger import EntryKind
from finance_dashboard.backend.domain.refunds import RefundPart
from finance_dashboard.backend.domain.sharing import (
    SELF,
    ExpenseShare,
    allocate,
    refund_parts,
    split_equally,
)
from finance_dashboard.composition import create_repositories, create_services


def amounts(*values):
    return [Decimal(value) for value in values]


def test_ten_euros_for_three_people():
    assert split_equally(Decimal("10.00"), 3) == amounts("3.34", "3.33", "3.33")
    assert split_equally(Decimal("0.02"), 3) == amounts("0.01", "0.01", "0")


def test_allocation_adds_up_and_favors_the_largest_remainders():
    parts = allocate(Decimal("10.00"), {"a": Decimal(1), "b": Decimal(2)})
    assert parts == {"a": Decimal("3.33"), "b": Decimal("6.67")}
    assert allocate(Decimal("5"), {"a": Decimal(0)}) == {"a": Decimal("5")}


def test_full_refund_of_a_shared_purchase_leaves_nothing():
    shares = {SELF: Decimal("3.34"), "erika": Decimal("3.33"), "max": Decimal("3.33")}
    parts = refund_parts(shares, [("r1", Decimal("4.00")), ("r2", Decimal("6.00"))])
    for person, share in shares.items():
        assert parts["r1"][person] + parts["r2"][person] == share
    assert sum(parts["r1"].values()) == Decimal("4.00")


class Setup:
    def __init__(self):
        self.shares = InMemoryRepository()
        self.repayments = InMemoryRepository()
        self.refunds = InMemoryRepository()
        self.corrections = InMemoryRepository()
        self.transactions = InMemoryRepository(
            transaction("dinner", amount="-90.00", day=1),
            transaction("hotel", amount="-300.00", day=2),
            transaction("hotel-back", amount="30.00", day=10),
            transaction("from-erika", amount="40.00", day=12),
            transaction("salary", amount="2000.00", day=28),
            transaction("rent", amount="-800.00", day=3),
        )
        self.ledger = LedgerService(
            InMemoryRepository(Account("giro", "Giro")),
            self.transactions,
            self.corrections,
            InMemoryRepository(),
            InMemoryRepository(),
            self.refunds,
            self.shares,
            self.repayments,
            InMemoryRepository(),
            InMemoryRepository(),
        )
        self.service = SharingService(
            self.ledger,
            InMemoryRepository(),
            InMemoryRepository(),
            self.shares,
            self.repayments,
        )
        self.trip = self.service.create_group("Urlaub")
        self.erika = self.service.add_person(self.trip.id, "Erika")
        self.max = self.service.add_person(self.trip.id, "Max")

    def entries(self):
        return {entry.transaction.id: entry for entry in self.ledger.entries()}

    def open_debts(self):
        return {d.person.name: d.open for d in self.service.debts(self.trip.id)}


@pytest.fixture
def setup():
    return Setup()


def test_only_the_own_share_is_spending(setup):
    everyone = [SELF, setup.erika.id, setup.max.id]
    setup.service.share("dinner", setup.trip.id, everyone)
    dinner = setup.entries()["dinner"]
    assert (dinner.kind, dinner.own_amount, dinner.is_shared) == (
        EntryKind.EXPENSE,
        Decimal("-30.00"),
        True,
    )


def test_payment_only_for_others_is_no_own_spending(setup):
    setup.service.share("dinner", setup.trip.id, [setup.erika.id])
    assert setup.entries()["dinner"].own_amount == 0


def test_shares_by_amount_must_add_up(setup):
    with pytest.raises(InvalidInputError) as error:
        setup.service.share(
            "hotel",
            setup.trip.id,
            [SELF, setup.erika.id],
            {SELF: Decimal("100"), setup.erika.id: Decimal("100")},
        )
    assert error.value.field == "amounts"
    setup.service.share(
        "hotel",
        setup.trip.id,
        [SELF, setup.erika.id],
        {SELF: Decimal("100"), setup.erika.id: Decimal("200")},
    )
    assert setup.open_debts() == {"Erika": Decimal("200"), "Max": Decimal("0")}


@pytest.mark.parametrize(
    ("transaction_id", "person_ids"),
    [("salary", [SELF]), ("dinner", []), ("dinner", ["stranger"])],
)
def test_rejects_impossible_share(setup, transaction_id, person_ids):
    with pytest.raises(InvalidInputError):
        setup.service.share(transaction_id, setup.trip.id, person_ids)
    assert setup.shares.items == ()


def test_refund_reduces_every_share_and_the_debts(setup):
    setup.service.share("hotel", setup.trip.id, [SELF, setup.erika.id, setup.max.id])
    setup.refunds.save([RefundPart("hotel-back", "hotel", None)])
    entries = setup.entries()
    assert entries["hotel"].own_amount == Decimal("-100.00")
    assert entries["hotel-back"].own_amount == Decimal("10.00")
    assert setup.open_debts() == {"Erika": Decimal("90.00"), "Max": Decimal("90.00")}


def test_refund_of_a_shared_and_an_own_purchase(setup):
    setup.service.share("hotel", setup.trip.id, [SELF, setup.erika.id, setup.max.id])
    setup.refunds.save(
        [
            RefundPart("hotel-back", "hotel", Decimal("15.00")),
            RefundPart("hotel-back", "rent", Decimal("15.00")),
        ]
    )
    refund = setup.entries()["hotel-back"]
    # A third of the hotel part, all of the rent part.
    assert refund.own_amount == Decimal("20.00")
    assert [part.own_amount for part in refund.parts] == [
        Decimal("5.00"),
        Decimal("15.00"),
    ]
    assert setup.open_debts() == {"Erika": Decimal("95.00"), "Max": Decimal("95.00")}


def test_repayment_reduces_the_debt_and_is_no_income(setup):
    setup.service.share("dinner", setup.trip.id, [SELF, setup.erika.id, setup.max.id])
    setup.service.repay("from-erika", setup.trip.id, setup.erika.id)
    repayment = setup.entries()["from-erika"]
    assert (repayment.kind, repayment.own_amount) == (EntryKind.REPAYMENT, 0)
    assert not repayment.accepts_category
    assert setup.open_debts() == {"Erika": Decimal("-10.00"), "Max": Decimal("30.00")}
    setup.service.unrepay("from-erika")
    assert setup.entries()["from-erika"].kind is EntryKind.INCOME


def test_rejects_impossible_repayment(setup):
    with pytest.raises(InvalidInputError):
        setup.service.repay("rent", setup.trip.id, setup.erika.id)
    other = setup.service.create_group("WG")
    with pytest.raises(InvalidInputError):
        setup.service.repay("from-erika", other.id, setup.erika.id)
    setup.ledger.set_transfer({"from-erika"}, True)
    with pytest.raises(InvalidInputError, match="Keine Umbuchung"):
        setup.service.repay("from-erika", setup.trip.id, setup.erika.id)


def test_shared_and_repaid_transactions_are_no_transfers(setup):
    setup.service.share("dinner", setup.trip.id, [SELF, setup.erika.id])
    with pytest.raises(InvalidInputError):
        setup.ledger.set_transfer({"dinner"}, True)


def test_people_and_groups_with_links_cannot_be_deleted(setup):
    setup.service.share("dinner", setup.trip.id, [SELF, setup.erika.id])
    with pytest.raises(InvalidInputError):
        setup.service.delete_person(setup.erika.id)
    with pytest.raises(InvalidInputError):
        setup.service.delete_group(setup.trip.id)
    setup.service.delete_person(setup.max.id)
    setup.service.unshare("dinner")
    setup.service.delete_group(setup.trip.id)
    assert setup.service.groups() == []


def test_rejects_unknown_group(setup):
    with pytest.raises(InvalidInputError):
        setup.service.share("dinner", "gone", [SELF])
    with pytest.raises(InvalidInputError):
        setup.service.add_person("gone", "Erika")
    assert setup.shares.items == ()


def test_links_to_deleted_transactions_do_not_block_deleting(setup):
    setup.service.share("dinner", setup.trip.id, [SELF, setup.erika.id])
    setup.transactions.save(t for t in setup.transactions.items if t.id != "dinner")
    setup.service.delete_person(setup.erika.id)
    setup.service.delete_group(setup.trip.id)
    assert setup.service.groups() == []


def test_deleting_removes_links_to_deleted_transactions(setup):
    setup.service.share("dinner", setup.trip.id, [SELF, setup.erika.id])
    setup.service.repay("from-erika", setup.trip.id, setup.erika.id)
    setup.transactions.save(
        t for t in setup.transactions.items if t.id not in ("dinner", "from-erika")
    )
    setup.service.delete_group(setup.trip.id)
    assert (setup.shares.items, setup.repayments.items) == ((), ())


def test_finds_the_repayment_of_a_transaction(setup):
    assert setup.service.repayment_of("from-erika") is None
    setup.service.repay("from-erika", setup.trip.id, setup.erika.id)
    assert setup.service.repayment_of("from-erika").person_id == setup.erika.id


def test_shared_and_refunded_transactions_are_linked(setup):
    setup.service.share("dinner", setup.trip.id, [SELF, setup.erika.id])
    setup.refunds.save([RefundPart("hotel-back", "hotel", None)])
    setup.service.repay("from-erika", setup.trip.id, setup.erika.id)
    linked = {id_ for id_, entry in setup.entries().items() if entry.is_linked}
    assert linked == {"dinner", "hotel", "hotel-back", "from-erika"}


def test_transactions_of_a_group_make_up_its_debts(setup):
    setup.service.share("hotel", setup.trip.id, [SELF, setup.erika.id])
    setup.service.share("dinner", setup.trip.id, [SELF, setup.max.id])
    setup.refunds.save(
        [
            RefundPart("hotel-back", "hotel", Decimal("20.00")),
            RefundPart("hotel-back", "rent", Decimal("10.00")),
        ]
    )
    setup.service.repay("from-erika", setup.trip.id, setup.erika.id)
    flat = setup.service.create_group("WG")
    assert setup.service.transaction_ids(setup.trip.id) == {
        "hotel",
        "dinner",
        "hotel-back",
        "from-erika",
    }
    assert setup.service.transaction_ids(flat.id) == set()
    setup.transactions.save(t for t in setup.transactions.items if t.id != "dinner")
    assert "dinner" not in setup.service.transaction_ids(setup.trip.id)


@pytest.mark.parametrize("name", [" ", "erika", "ICH"])
def test_rejects_invalid_person_name(setup, name):
    with pytest.raises(InvalidInputError):
        setup.service.add_person(setup.trip.id, name)


def test_same_name_is_allowed_in_another_group(setup):
    flat = setup.service.create_group("WG")
    setup.service.add_person(flat.id, "Erika")
    with pytest.raises(InvalidInputError):
        setup.service.create_group("urlaub")


def test_deleting_an_account_removes_its_shares_and_repayments(tmp_path):
    services = create_services(create_repositories(tmp_path))
    repositories = create_repositories(tmp_path)
    account = services.accounts.create("Girokonto")
    repositories.transactions.save(
        [
            transaction("dinner", account.id, amount="-90.00"),
            transaction("back", account.id, amount="45.00"),
        ]
    )
    group = services.sharing.create_group("WG")
    erika = services.sharing.add_person(group.id, "Erika")
    services.sharing.share("dinner", group.id, [SELF, erika.id])
    services.sharing.repay("back", group.id, erika.id)
    services.accounts.delete(account.id)
    assert repositories.shares.load() == ()
    assert repositories.repayments.load() == ()
    services.sharing.delete_person(erika.id)
