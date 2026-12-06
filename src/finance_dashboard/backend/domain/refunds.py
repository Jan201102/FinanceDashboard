"""Refunds that the user linked to one or more purchases (ANA-5)."""

from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from enum import Enum, auto
from datetime import timedelta
from decimal import Decimal

from finance_dashboard.backend.domain.accounts import normalize_iban
from finance_dashboard.backend.domain.ledger import EntryKind, LedgerEntry
from finance_dashboard.backend.domain.sharing import CENT

# Purchases older than this are listed only on request.
SUGGESTION_PERIOD = timedelta(days=365)


@dataclass(frozen=True)
class RefundPart:
    """The part of an incoming payment that gives back part or all of one purchase.

    The amount is positive. It is None only in files from before refunds could be
    split, where it means the whole refund; resolve_amounts fills it in.
    """

    refund_id: str
    purchase_id: str
    amount: Decimal | None

    @property
    def transaction_ids(self) -> tuple[str, ...]:
        return (self.refund_id, self.purchase_id)


class LinkProblem(Enum):
    """Why a payment cannot be linked to the chosen purchases as their refund."""

    REFUND_IS_TRANSFER = auto()
    REFUND_IS_NO_INCOME = auto()
    REFUND_HAS_DEDUCTIONS = auto()
    NO_PURCHASE = auto()
    PURCHASE_IS_NO_EXPENSE = auto()
    PURCHASE_IS_LATER = auto()
    INVALID_AMOUNT = auto()
    TOO_HIGH = auto()
    WRONG_SUM = auto()


@dataclass(frozen=True)
class PurchaseCandidate:
    """A purchase that a refund can belong to. Remaining is what is not refunded yet."""

    entry: LedgerEntry
    remaining: Decimal


def resolve_amounts(
    parts: Iterable[RefundPart], amounts: Mapping[str, Decimal]
) -> list[RefundPart]:
    """Give parts from old files the full amount of their refund, by transaction ID."""
    return [
        (
            part
            if part.amount is not None
            else replace(part, amount=amounts[part.refund_id])
        )
        for part in parts
    ]


def remaining_amounts(
    entries: Iterable[LedgerEntry],
    parts: Iterable[RefundPart],
    except_refund_id: str,
) -> dict[str, Decimal]:
    """Return the amount of each purchase that the other refunds leave open.

    The parts must have resolved amounts.
    """
    remaining = {
        entry.transaction.id: -entry.transaction.details.amount
        for entry in entries
        if entry.transaction.details.amount < 0
    }
    for part in parts:
        if part.refund_id != except_refund_id and part.purchase_id in remaining:
            remaining[part.purchase_id] -= part.amount or Decimal(0)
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


def purchase_problem(refund: LedgerEntry, purchase: LedgerEntry) -> LinkProblem | None:
    """Return why the refund cannot give back part of the purchase, or None if it can."""
    if purchase.kind is not EntryKind.EXPENSE:
        return LinkProblem.PURCHASE_IS_NO_EXPENSE
    booking_date = purchase.transaction.details.booking_date
    if booking_date > refund.transaction.details.booking_date:
        return LinkProblem.PURCHASE_IS_LATER
    return None


def link_problem(
    refund: LedgerEntry,
    parts: Sequence[tuple[LedgerEntry, Decimal]],
    remaining: Mapping[str, Decimal],
) -> LinkProblem | None:
    """Return why the refund cannot be split between the purchases as given.

    The parts are (purchase, amount). Remaining is as remaining_amounts returns it.
    The purchases can differ in category and account: each part counts for its own.
    """
    if problem := refund_problem(refund):
        return problem
    if not parts:
        return LinkProblem.NO_PURCHASE
    for purchase, _ in parts:
        if problem := purchase_problem(refund, purchase):
            return problem
    amounts = [amount for _, amount in parts]
    if any(amount <= 0 or amount != amount.quantize(CENT) for amount in amounts):
        return LinkProblem.INVALID_AMOUNT
    if any(
        amount > remaining.get(purchase.transaction.id, Decimal(0))
        for purchase, amount in parts
    ):
        return LinkProblem.TOO_HIGH
    if sum(amounts, Decimal(0)) != refund.transaction.details.amount:
        return LinkProblem.WRONG_SUM
    return None


def find_candidates(
    refund: LedgerEntry,
    entries: Sequence[LedgerEntry],
    parts: Iterable[RefundPart],
    include_older: bool = False,
) -> list[PurchaseCandidate]:
    """Return the purchases that the refund can belong to, the most likely first.

    Purchases from before the suggestion period are left out unless requested, and
    so are those that are refunded completely already.

    A purchase with exactly the refunded amount open comes first, then those from the
    same counterparty, then those close in time.
    """
    details = refund.transaction.details
    remaining = remaining_amounts(entries, parts, refund.transaction.id)
    candidates = [
        PurchaseCandidate(entry, remaining[entry.transaction.id])
        for entry in entries
        if remaining.get(entry.transaction.id, Decimal(0)) > 0
        and purchase_problem(refund, entry) is None
        and (
            include_older
            or entry.transaction.details.booking_date
            >= details.booking_date - SUGGESTION_PERIOD
        )
    ]
    return sorted(
        candidates,
        key=lambda candidate: (
            candidate.remaining != details.amount,
            not same_counterparty(refund, candidate.entry),
            details.booking_date - candidate.entry.transaction.details.booking_date,
        ),
    )


def valid_parts(
    parts: Iterable[RefundPart], transaction_ids: Collection[str]
) -> list[RefundPart]:
    """Return the parts whose refund and purchase both exist.

    Others can remain after restoring an older backup. They are ignored everywhere.
    """
    return [
        part
        for part in parts
        if part.refund_id in transaction_ids and part.purchase_id in transaction_ids
    ]


def same_counterparty(first: LedgerEntry, second: LedgerEntry) -> bool:
    a, b = first.transaction.details, second.transaction.details
    same_iban = a.counterparty_iban and normalize_iban(a.counterparty_iban) == (
        normalize_iban(b.counterparty_iban)
    )
    same_name = a.counterparty.casefold() == b.counterparty.casefold()
    return bool(same_iban or (a.counterparty and same_name))
