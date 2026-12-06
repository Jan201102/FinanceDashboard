"""Refunds that the user linked to the original purchase (ANA-5)."""

from collections.abc import Collection, Iterable, Sequence
from dataclasses import dataclass
from enum import Enum, auto
from datetime import timedelta
from decimal import Decimal

from finance_dashboard.backend.domain.accounts import normalize_iban
from finance_dashboard.backend.domain.ledger import EntryKind, LedgerEntry

# Purchases older than this are listed only on request.
SUGGESTION_PERIOD = timedelta(days=365)


@dataclass(frozen=True)
class Refund:
    """An incoming payment that gives back part or all of a purchase."""

    refund_id: str
    purchase_id: str

    @property
    def transaction_ids(self) -> tuple[str, ...]:
        return (self.refund_id, self.purchase_id)


class LinkProblem(Enum):
    """Why a payment cannot be linked to a purchase as its refund."""

    REFUND_IS_TRANSFER = auto()
    REFUND_IS_NO_INCOME = auto()
    REFUND_HAS_DEDUCTIONS = auto()
    PURCHASE_IS_NO_EXPENSE = auto()
    PURCHASE_IS_LATER = auto()
    TOO_HIGH = auto()


@dataclass(frozen=True)
class PurchaseCandidate:
    """A purchase that a refund can belong to. Remaining is what is not refunded yet."""

    entry: LedgerEntry
    remaining: Decimal


def remaining_amounts(
    entries: Iterable[LedgerEntry], refunds: Iterable[Refund], except_refund_id: str
) -> dict[str, Decimal]:
    """Return the amount of each purchase that the other refunds leave open."""
    amounts = {
        entry.transaction.id: entry.transaction.details.amount for entry in entries
    }
    remaining = {id_: -amount for id_, amount in amounts.items() if amount < 0}
    for refund in refunds:
        if refund.refund_id != except_refund_id and refund.purchase_id in remaining:
            remaining[refund.purchase_id] -= amounts.get(refund.refund_id, Decimal(0))
    return remaining


def refund_problem(refund: LedgerEntry) -> LinkProblem | None:
    """Return why the payment cannot be a refund of any purchase, or None if it can.

    Transfers must first be marked as no transfer. Otherwise, linking one side of a
    transfer would make the other side count as spending or income.
    """
    if refund.kind is EntryKind.TRANSFER:
        return LinkProblem.REFUND_IS_TRANSFER
    if refund.kind not in (EntryKind.INCOME, EntryKind.REFUND):
        return LinkProblem.REFUND_IS_NO_INCOME
    if refund.transaction.details.amount <= 0:
        return LinkProblem.REFUND_IS_NO_INCOME
    if refund.has_deductions:
        return LinkProblem.REFUND_HAS_DEDUCTIONS
    return None


def link_problem(
    refund: LedgerEntry, purchase: LedgerEntry, remaining: Decimal
) -> LinkProblem | None:
    """Return why the refund cannot belong to the purchase, or None if it can."""
    refund_details = refund.transaction.details
    if problem := refund_problem(refund):
        return problem
    if purchase.kind is not EntryKind.EXPENSE:
        return LinkProblem.PURCHASE_IS_NO_EXPENSE
    if purchase.transaction.details.booking_date > refund_details.booking_date:
        return LinkProblem.PURCHASE_IS_LATER
    if refund_details.amount > remaining:
        return LinkProblem.TOO_HIGH
    return None


def find_candidates(
    refund: LedgerEntry,
    entries: Sequence[LedgerEntry],
    refunds: Iterable[Refund],
    include_older: bool = False,
) -> list[PurchaseCandidate]:
    """Return the purchases that the refund can belong to, the most likely first.

    Purchases from before the suggestion period are left out unless requested.

    A purchase with exactly the refunded amount open comes first, then those from the
    same counterparty, then those close in time.
    """
    details = refund.transaction.details
    remaining = remaining_amounts(entries, refunds, refund.transaction.id)
    candidates = [
        PurchaseCandidate(entry, remaining[entry.transaction.id])
        for entry in entries
        if entry.transaction.id in remaining
        and (
            include_older
            or entry.transaction.details.booking_date
            >= details.booking_date - SUGGESTION_PERIOD
        )
        and link_problem(refund, entry, remaining[entry.transaction.id]) is None
    ]
    return sorted(
        candidates,
        key=lambda candidate: (
            candidate.remaining != details.amount,
            not same_counterparty(refund, candidate.entry),
            details.booking_date - candidate.entry.transaction.details.booking_date,
        ),
    )


def valid_refunds(
    refunds: Iterable[Refund], transaction_ids: Collection[str]
) -> list[Refund]:
    """Return the links whose refund and purchase both exist.

    Others can remain after restoring an older backup. They are ignored everywhere.
    """
    return [
        refund
        for refund in refunds
        if refund.refund_id in transaction_ids and refund.purchase_id in transaction_ids
    ]


def purchases_by_refund(refunds: Iterable[Refund]) -> dict[str, str]:
    return {refund.refund_id: refund.purchase_id for refund in refunds}


def same_counterparty(first: LedgerEntry, second: LedgerEntry) -> bool:
    a, b = first.transaction.details, second.transaction.details
    same_iban = a.counterparty_iban and normalize_iban(a.counterparty_iban) == (
        normalize_iban(b.counterparty_iban)
    )
    same_name = a.counterparty.casefold() == b.counterparty.casefold()
    return bool(same_iban or (a.counterparty and same_name))
