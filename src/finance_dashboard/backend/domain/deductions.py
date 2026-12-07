"""Deductions: outgoing payments that give back part of earlier incomes (ANA-8).

Examples are cashback passed on to someone else or salary paid back to the employer.
"""

from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from enum import Enum, auto

from finance_dashboard.backend.domain.ledger import EntryKind, LedgerEntry
from finance_dashboard.backend.domain.refunds import (
    SUGGESTION_PERIOD,
    same_counterparty,
)
from finance_dashboard.backend.domain.sharing import CENT


@dataclass(frozen=True)
class DeductionPart:
    """The part of a deduction that reduces one income. The amount is positive."""

    deduction_id: str
    income_id: str
    amount: Decimal

    @property
    def transaction_ids(self) -> tuple[str, ...]:
        return (self.deduction_id, self.income_id)


class DeductionProblem(Enum):
    """Why a payment cannot be linked to the chosen incomes as a deduction."""

    DEDUCTION_IS_TRANSFER = auto()
    DEDUCTION_IS_NO_EXPENSE = auto()
    NO_INCOME = auto()
    INCOME_IS_NO_INCOME = auto()
    INCOME_IS_LATER = auto()
    OTHER_ACCOUNT = auto()
    INVALID_AMOUNT = auto()
    TOO_HIGH = auto()
    WRONG_SUM = auto()


@dataclass(frozen=True)
class IncomeCandidate:
    """An income that a deduction can reduce. Remaining is what other deductions
    leave of it."""

    entry: LedgerEntry
    remaining: Decimal


def deduction_problem(deduction: LedgerEntry) -> DeductionProblem | None:
    """Return why the payment cannot be a deduction at all, or None if it can.

    Transfers must first be marked as no transfer, as for refunds. Shared purchases
    and purchases with refunds are linked already, so they are no plain expense.
    """
    if deduction.kind is EntryKind.TRANSFER:
        return DeductionProblem.DEDUCTION_IS_TRANSFER
    if deduction.kind is EntryKind.DEDUCTION:
        return None
    if deduction.kind is not EntryKind.EXPENSE or deduction.is_linked:
        return DeductionProblem.DEDUCTION_IS_NO_EXPENSE
    return None


def income_problem(
    deduction: LedgerEntry, income: LedgerEntry
) -> DeductionProblem | None:
    """Return why the deduction cannot reduce the income, or None if it can."""
    if income.kind is not EntryKind.INCOME:
        return DeductionProblem.INCOME_IS_NO_INCOME
    booking_date = income.transaction.details.booking_date
    if booking_date > deduction.transaction.details.booking_date:
        return DeductionProblem.INCOME_IS_LATER
    return None


def remaining_incomes(
    entries: Iterable[LedgerEntry],
    parts: Iterable[DeductionPart],
    except_deduction_id: str,
) -> dict[str, Decimal]:
    """Return the amount of each income that the other deductions leave open."""
    remaining = {
        entry.transaction.id: entry.transaction.details.amount
        for entry in entries
        if entry.kind is EntryKind.INCOME
    }
    for part in parts:
        if part.deduction_id != except_deduction_id and part.income_id in remaining:
            remaining[part.income_id] -= part.amount
    return remaining


def link_problem(
    deduction: LedgerEntry,
    parts: Sequence[tuple[LedgerEntry, Decimal]],
    remaining: Mapping[str, Decimal],
) -> DeductionProblem | None:
    """Return why the deduction cannot be split between the incomes as given.

    The parts are (income, amount). Remaining is as remaining_incomes returns it.
    """
    if problem := deduction_problem(deduction):
        return problem
    if not parts:
        return DeductionProblem.NO_INCOME
    for income, _ in parts:
        if problem := income_problem(deduction, income):
            return problem
    if len({income.transaction.account_id for income, _ in parts}) > 1:
        return DeductionProblem.OTHER_ACCOUNT
    amounts = [amount for _, amount in parts]
    if any(amount <= 0 or amount != amount.quantize(CENT) for amount in amounts):
        return DeductionProblem.INVALID_AMOUNT
    if any(
        amount > remaining.get(income.transaction.id, Decimal(0))
        for income, amount in parts
    ):
        return DeductionProblem.TOO_HIGH
    if sum(amounts, Decimal(0)) != -deduction.transaction.details.amount:
        return DeductionProblem.WRONG_SUM
    return None


def find_candidates(
    deduction: LedgerEntry,
    entries: Sequence[LedgerEntry],
    parts: Iterable[DeductionPart],
    include_older: bool = False,
) -> list[IncomeCandidate]:
    """Return the incomes that the deduction can reduce, the most likely first.

    Incomes from before the suggestion period are left out unless requested. Those
    from the same counterparty come first, then those close in time.
    """
    details = deduction.transaction.details
    remaining = remaining_incomes(entries, parts, deduction.transaction.id)
    candidates = [
        IncomeCandidate(entry, remaining[entry.transaction.id])
        for entry in entries
        if remaining.get(entry.transaction.id, Decimal(0)) > 0
        and income_problem(deduction, entry) is None
        and (
            include_older
            or entry.transaction.details.booking_date
            >= details.booking_date - SUGGESTION_PERIOD
        )
    ]
    return sorted(
        candidates,
        key=lambda candidate: (
            not same_counterparty(deduction, candidate.entry),
            details.booking_date - candidate.entry.transaction.details.booking_date,
        ),
    )


def valid_parts(
    parts: Iterable[DeductionPart], transaction_ids: Collection[str]
) -> list[DeductionPart]:
    """Return the parts whose deduction and income both exist, as valid_refunds."""
    return [
        part
        for part in parts
        if part.deduction_id in transaction_ids and part.income_id in transaction_ids
    ]


def parts_by_deduction(
    parts: Iterable[DeductionPart],
) -> dict[str, list[tuple[str, Decimal]]]:
    """Return the parts of each deduction by its ID, as (income ID, amount)."""
    result: dict[str, list[tuple[str, Decimal]]] = {}
    for part in parts:
        result.setdefault(part.deduction_id, []).append((part.income_id, part.amount))
    return result
