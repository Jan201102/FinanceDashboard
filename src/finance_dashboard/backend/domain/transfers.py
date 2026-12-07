"""Detection of transfers between the user's own accounts (IMP-7)."""

from collections import defaultdict
from collections.abc import Collection, Iterable, Sequence
from dataclasses import dataclass
from decimal import Decimal

from finance_dashboard.backend.domain.accounts import Account, normalize_iban
from finance_dashboard.backend.domain.transactions import Transaction

MAX_DAYS_BETWEEN_BOOKINGS = 5


@dataclass(frozen=True)
class TransferCorrection:
    """Decision of the user that overrides the detection (IMP-8)."""

    transaction_id: str
    is_transfer: bool

    @property
    def transaction_ids(self) -> tuple[str, ...]:
        return (self.transaction_id,)


def find_transfers(
    accounts: Iterable[Account],
    transactions: Iterable[Transaction],
    corrections: Iterable[TransferCorrection],
    linked_ids: Collection[str] = (),
) -> set[str]:
    """Return the IDs of all transactions that are transfers.

    Transactions the user linked otherwise, e.g. as a refund, are never transfers.
    """
    decisions = {c.transaction_id: c.is_transfer for c in corrections}
    ibans = {account.id: normalize_iban(account.iban) for account in accounts}
    # A transaction the user excluded must not mark its counterpart as a transfer.
    candidates = [
        t for t in transactions if decisions.get(t.id, True) and t.id not in linked_ids
    ]

    marked = {t.id for t in candidates if decisions.get(t.id)}
    by_iban = _find_by_iban(candidates, ibans)
    counterparts = _find_counterparts(candidates, by_iban, ibans)
    remaining = [t for t in candidates if t.id not in by_iban.keys() | counterparts]
    return marked | by_iban.keys() | counterparts | _find_pairs(remaining, ibans)


def _find_by_iban(
    transactions: Iterable[Transaction], ibans: dict[str, str]
) -> dict[str, str]:
    """Return the other own account for each transaction that names its IBAN."""
    owners = {iban: account_id for account_id, iban in ibans.items() if iban}
    other_accounts = {}
    for transaction in transactions:
        owner = owners.get(normalize_iban(transaction.details.counterparty_iban))
        if owner is not None and owner != transaction.account_id:
            other_accounts[transaction.id] = owner
    return other_accounts


def _find_counterparts(
    transactions: Sequence[Transaction],
    other_accounts: dict[str, str],
    ibans: dict[str, str],
) -> set[str]:
    """Find the other side of transfers of which only one side names an IBAN."""
    by_amount = _group_by_amount(transactions)
    return _match_closest(
        # A counterpart that names the IBAN as well is the best match.
        (
            other.id not in other_accounts,
            _days_between(transaction, other),
            transaction.id,
            other.id,
        )
        for transaction in transactions
        if transaction.id in other_accounts
        for other in by_amount[-transaction.details.amount]
        if other.account_id == other_accounts[transaction.id]
        and _is_close(transaction, other)
        # A counterpart that names an own account must name this one.
        and other_accounts.get(other.id, transaction.account_id)
        == transaction.account_id
        and _can_come_from(other, ibans.get(transaction.account_id, ""))
    )


def _can_come_from(transaction: Transaction, iban: str) -> bool:
    """Return whether the counterparty can be the account with this IBAN."""
    counterparty_iban = normalize_iban(transaction.details.counterparty_iban)
    return not iban or counterparty_iban in ("", iban)


def _find_pairs(transactions: Sequence[Transaction], ibans: dict[str, str]) -> set[str]:
    """Find opposite bookings if an account, e.g. a credit card, has no IBAN."""
    by_amount = _group_by_amount(transactions)
    return _match_closest(
        (_days_between(outgoing, incoming), outgoing.id, incoming.id)
        for outgoing in transactions
        if outgoing.details.amount < 0
        for incoming in by_amount[-outgoing.details.amount]
        if outgoing.account_id != incoming.account_id
        and not (ibans.get(outgoing.account_id) and ibans.get(incoming.account_id))
        and _is_close(outgoing, incoming)
    )


def _match_closest(pairs: Iterable[tuple]) -> set[str]:
    """Return the IDs in the best pairs, using each transaction only once.

    A pair consists of its rank, where lower is better, and two transaction IDs.
    """
    matched: set[str] = set()
    for *_, first_id, second_id in sorted(pairs):
        if first_id not in matched and second_id not in matched:
            matched |= {first_id, second_id}
    return matched


def _group_by_amount(
    transactions: Iterable[Transaction],
) -> defaultdict[Decimal, list[Transaction]]:
    groups = defaultdict(list)
    for transaction in transactions:
        groups[transaction.details.amount].append(transaction)
    return groups


def _is_close(first: Transaction, second: Transaction) -> bool:
    return _days_between(first, second) <= MAX_DAYS_BETWEEN_BOOKINGS


def _days_between(first: Transaction, second: Transaction) -> int:
    return abs((first.details.booking_date - second.details.booking_date).days)
