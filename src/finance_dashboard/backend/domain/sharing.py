"""Groups, shared expenses and repayments (GRP).

The calculations work on IDs and amounts only, so that both the ledger and the debts
can use them without depending on each other.
"""

from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from decimal import ROUND_FLOOR, Decimal

SELF = ""
"""Person ID of the user in shares, who is no stored person."""

CENT = Decimal("0.01")


@dataclass(frozen=True)
class Group:
    id: str
    name: str


@dataclass(frozen=True)
class Person:
    """A person in one group. The same human in two groups is two persons."""

    id: str
    group_id: str
    name: str


@dataclass(frozen=True)
class ExpenseShare:
    """The part of an outgoing payment that one person, or the user, pays (GRP-3)."""

    transaction_id: str
    group_id: str
    person_id: str
    amount: Decimal

    @property
    def transaction_ids(self) -> tuple[str, ...]:
        return (self.transaction_id,)


@dataclass(frozen=True)
class Repayment:
    """An incoming payment with which a person pays back their shares (GRP-4)."""

    transaction_id: str
    group_id: str
    person_id: str

    @property
    def transaction_ids(self) -> tuple[str, ...]:
        return (self.transaction_id,)


@dataclass(frozen=True)
class Debt:
    """What a person still owes the user in a group (GRP-5). Negative if overpaid."""

    person: Person
    shares: Decimal
    refunded: Decimal
    repaid: Decimal

    @property
    def open(self) -> Decimal:
        return self.shares - self.refunded - self.repaid


def split_equally(total: Decimal, count: int) -> list[Decimal]:
    """Split an amount into equal parts in whole cents. The first get leftover cents."""
    cents = int(total / CENT)
    base, rest = divmod(cents, count)
    return [(base + (1 if i < rest else 0)) * CENT for i in range(count)]


def allocate[K](amount: Decimal, weights: Mapping[K, Decimal]) -> dict[K, Decimal]:
    """Split an amount in proportion to the weights, in whole cents, without a rest.

    Cents left after rounding down go to the largest remainders, the first on ties.
    Without any weight, the first key gets everything.
    """
    keys = list(weights)
    total_weight = sum(weights.values(), Decimal(0))
    if total_weight <= 0:
        return {key: amount if i == 0 else Decimal(0) for i, key in enumerate(keys)}
    exact = {key: amount / CENT * weights[key] / total_weight for key in keys}
    cents = {
        key: int(value.to_integral_value(ROUND_FLOOR)) for key, value in exact.items()
    }
    missing = int(amount / CENT) - sum(cents.values())
    by_remainder = sorted(keys, key=lambda key: -(exact[key] - cents[key]))
    for key in by_remainder[:missing]:
        cents[key] += 1
    return {key: cents[key] * CENT for key in keys}


def refund_parts(
    shares: Mapping[str, Decimal], refunds: Sequence[tuple[str, Decimal]]
) -> dict[str, dict[str, Decimal]]:
    """Split the refunds of a shared purchase between the people who share it.

    The refunds are (refund ID, amount) in the order they were booked. Each one is
    split in proportion to what is left of each share, so that a full refund leaves
    exactly nothing. Returns the parts by person ID for each refund ID.
    """
    remaining = dict(shares)
    parts = {}
    for refund_id, amount in refunds:
        part = allocate(amount, remaining)
        for person_id, value in part.items():
            remaining[person_id] -= value
        parts[refund_id] = part
    return parts


def shares_by_transaction(
    shares: Iterable[ExpenseShare],
) -> dict[str, dict[str, Decimal]]:
    result: defaultdict[str, dict[str, Decimal]] = defaultdict(dict)
    for share in shares:
        result[share.transaction_id][share.person_id] = share.amount
    return dict(result)


def own_amounts(
    shares: Mapping[str, Mapping[str, Decimal]],
    refunds: Mapping[str, dict[str, Decimal]],
) -> dict[str, Decimal]:
    """Return the signed own amount of shared purchases and of their refunds.

    The shares are by purchase ID, the refund parts by refund ID as refund_parts
    returns them.
    """
    amounts = {
        purchase_id: -people.get(SELF, Decimal(0))
        for purchase_id, people in shares.items()
    }
    for refund_id, parts in refunds.items():
        amounts[refund_id] = parts.get(SELF, Decimal(0))
    return amounts


def total_by_person(parts: Iterable[Mapping[str, Decimal]]) -> dict[str, Decimal]:
    """Add up amounts by person ID, e.g. refund parts or repayments."""
    totals: defaultdict[str, Decimal] = defaultdict(Decimal)
    for part in parts:
        for person_id, amount in part.items():
            totals[person_id] += amount
    return dict(totals)


def debts(
    people: Iterable[Person],
    shares: Iterable[ExpenseShare],
    refunded: Mapping[str, Decimal],
    repaid: Mapping[str, Decimal],
) -> list[Debt]:
    """Return the debt of each person. Refunded and repaid are by person ID."""
    owed: defaultdict[str, Decimal] = defaultdict(Decimal)
    for share in shares:
        owed[share.person_id] += share.amount
    return [
        Debt(
            person,
            owed[person.id],
            refunded.get(person.id, Decimal(0)),
            repaid.get(person.id, Decimal(0)),
        )
        for person in people
    ]
