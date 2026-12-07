"""The ledger says what each transaction means for the user's own finances.

Analyses and budgets use only ledger entries, never the imported amounts.
"""

from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from enum import Enum, auto

from finance_dashboard.backend.domain.transactions import Transaction


class EntryKind(Enum):
    EXPENSE = auto()
    INCOME = auto()
    TRANSFER = auto()
    REFUND = auto()
    REPAYMENT = auto()
    DEDUCTION = auto()


@dataclass(frozen=True)
class EntryPart:
    """The part of an entry that counts for one category, account and day.

    A refund has one part per purchase it gives back, with the day of that purchase,
    so that it reduces the spending of the month in which the money was spent
    (ANA-5). A deduction has one part per income it reduces, with the category of
    that income and its own day (ANA-9). Every other entry has just one part, with
    its own day. The day is the settlement date, which is the booking date unless
    the user changed it (TRA-5).
    """

    category_id: str | None
    account_id: str
    own_amount: Decimal
    count_date: date


@dataclass(frozen=True)
class SettlementDate:
    """The day on which a transaction counts in analyses, set by the user (TRA-5)."""

    transaction_id: str
    day: date

    @property
    def transaction_ids(self) -> tuple[str, ...]:
        return (self.transaction_id,)


@dataclass(frozen=True)
class LedgerEntry:
    """The own amount is the signed part of the amount that counts for the user.

    The category is None for unassigned transactions, transfers, repayments and
    deductions. A refund counts for the category and the account of each of its
    purchases, by part. A deduction has the account of its incomes. Of a shared
    purchase, and of its refunds, only the part of the user counts.
    """

    transaction: Transaction
    kind: EntryKind
    category_id: str | None
    own_amount: Decimal
    original_account_id: str | None = None
    """The account of the incomes of a deduction, or of the purchases of a refund if
    they share one."""
    linked_parts: tuple[EntryPart, ...] = ()
    """The parts of a refund, one per purchase, or of a deduction, one per income."""
    is_shared: bool = False
    """Whether the user shared the purchase with a group."""
    has_deductions: bool = False
    """Whether deductions reduce the income."""
    is_linked: bool = False
    """Whether the user linked the transaction to another or to a group, which
    beats the detection of transfers."""
    settlement_date: date | None = None
    """The day set by the user on which the transaction counts, if any (TRA-5)."""

    @property
    def count_date(self) -> date:
        """Return the settlement date, which defaults to the booking date (TRA-5)."""
        return self.settlement_date or self.transaction.details.booking_date

    @property
    def account_id(self) -> str:
        """Return the account the entry counts for, which differs for refunds and
        deductions. A refund of purchases in several accounts counts for each by
        its parts, and this is the account it was booked in."""
        return self.original_account_id or self.transaction.account_id

    @property
    def parts(self) -> tuple[EntryPart, ...]:
        """Return what counts for which category and account."""
        if self.linked_parts:
            return self.linked_parts
        return (
            EntryPart(
                self.category_id,
                self.account_id,
                self.own_amount,
                self.count_date,
            ),
        )

    @property
    def category_ids(self) -> set[str | None]:
        """Return the categories the entry counts for, several for some refunds and
        deductions."""
        return {part.category_id for part in self.parts}

    def narrowed(self, account_ids: Collection[str]) -> "LedgerEntry | None":
        """Return the entry with only the parts that count for the accounts, or None
        if none does."""
        parts = tuple(p for p in self.parts if p.account_id in account_ids)
        if not parts:
            return None
        if not self.linked_parts or parts == self.linked_parts:
            return self
        if self.kind is EntryKind.DEDUCTION:
            # Linking requires one account for all incomes, but stored data may not.
            return replace(
                self,
                own_amount=sum((part.own_amount for part in parts), Decimal(0)),
                original_account_id=parts[0].account_id,
                linked_parts=parts,
            )
        return replace(
            _refund_entry(self.transaction, parts, is_linked=self.is_linked),
            settlement_date=self.settlement_date,
        )

    @property
    def counts(self) -> bool:
        """Whether the entry counts as spending or income at all."""
        return self.kind not in (EntryKind.TRANSFER, EntryKind.REPAYMENT)

    @property
    def accepts_category(self) -> bool:
        """Whether the transaction can have a category of its own."""
        return self.kind in (EntryKind.EXPENSE, EntryKind.INCOME)

    @property
    def is_unassigned(self) -> bool:
        return self.accepts_category and self.category_id is None


def create_ledger(
    transactions: Iterable[Transaction],
    transfer_ids: Collection[str],
    categories: Mapping[str, str],
    refunds: Mapping[str, Sequence[tuple[str, Decimal]]],
    own_amounts: Mapping[str, Decimal] | None = None,
    repayment_ids: Collection[str] = (),
    linked_ids: Collection[str] = (),
    deductions: Mapping[str, Sequence[tuple[str, Decimal]]] | None = None,
    deducted_ids: Collection[str] = (),
    settlement_dates: Mapping[str, date] | None = None,
) -> list[LedgerEntry]:
    """Create one entry per transaction. IDs of deleted transactions are ignored.

    The categories are the category IDs by transaction ID. The refunds are the parts of
    each refund by its ID, as (purchase ID, own amount), so of a shared purchase only
    the part of the user. The own amounts of shared purchases replace the full
    amounts. Repayments count neither as income nor as spending (ANA-4). The linked
    IDs are those of all transactions the user linked to others. The deductions are
    the parts of each deduction by its ID, as (income ID, amount), the deducted IDs
    those of the incomes that deductions reduce (ANA-8). A deduction counts for the
    category and account of each of its incomes (ANA-9). The settlement dates are
    the days set by the user by transaction ID (TRA-5). A refund counts on those of
    its purchases.
    """
    transactions = list(transactions)
    by_id = {transaction.id: transaction for transaction in transactions}
    settlement_dates = settlement_dates or {}
    count_dates = {
        id_: settlement_dates.get(id_, transaction.details.booking_date)
        for id_, transaction in by_id.items()
    }
    entries = []
    for transaction in transactions:
        id_ = transaction.id
        amount = (own_amounts or {}).get(id_, transaction.details.amount)
        refund_parts = tuple(
            EntryPart(
                categories.get(purchase_id),
                by_id[purchase_id].account_id,
                own_amount,
                count_dates[purchase_id],
            )
            for purchase_id, own_amount in refunds.get(id_, ())
            if purchase_id in by_id
        )
        if refund_parts:
            entry = _refund_entry(transaction, refund_parts)
        elif deduction_parts := _deduction_parts(
            transaction,
            (deductions or {}).get(id_, ()),
            by_id,
            categories,
            count_dates[id_],
        ):
            entry = LedgerEntry(
                transaction,
                EntryKind.DEDUCTION,
                None,
                transaction.details.amount,
                original_account_id=deduction_parts[0].account_id,
                linked_parts=deduction_parts,
            )
        elif id_ in repayment_ids:
            entry = LedgerEntry(transaction, EntryKind.REPAYMENT, None, Decimal(0))
        elif id_ in transfer_ids:
            entry = LedgerEntry(transaction, EntryKind.TRANSFER, None, Decimal(0))
        else:
            entry = LedgerEntry(
                transaction,
                _plain_kind(transaction),
                categories.get(id_),
                amount,
                is_shared=id_ in (own_amounts or {}),
                has_deductions=id_ in deducted_ids,
            )
        # A refund counts on the days of its purchases. A date stored before it was
        # linked is kept for when it is unlinked again.
        entry = replace(
            entry,
            is_linked=id_ in linked_ids,
            settlement_date=(
                None if entry.kind is EntryKind.REFUND else settlement_dates.get(id_)
            ),
        )
        entries.append(entry)
    return entries


def _refund_entry(
    transaction: Transaction, parts: tuple[EntryPart, ...], is_linked: bool = False
) -> LedgerEntry:
    """A refund has a category and account of its own only if all parts share it."""
    category_ids = {part.category_id for part in parts}
    account_ids = {part.account_id for part in parts}
    return LedgerEntry(
        transaction,
        EntryKind.REFUND,
        category_ids.pop() if len(category_ids) == 1 else None,
        sum((part.own_amount for part in parts), Decimal(0)),
        original_account_id=account_ids.pop() if len(account_ids) == 1 else None,
        linked_parts=parts,
        is_linked=is_linked,
    )


def _deduction_parts(
    deduction: Transaction,
    incomes: Sequence[tuple[str, Decimal]],
    by_id: Mapping[str, Transaction],
    categories: Mapping[str, str],
    count_date: date,
) -> tuple[EntryPart, ...]:
    """Return one part per income, with the category and account of the income.

    The parts count on the day of the deduction, not of its incomes.
    What the stored parts leave of the amount stays unassigned, so that the parts
    always add up to the deduction.
    """
    found = [(by_id[id_], amount) for id_, amount in incomes if id_ in by_id]
    if not found:
        return ()
    parts = [
        EntryPart(categories.get(income.id), income.account_id, -amount, count_date)
        for income, amount in found
    ]
    rest = deduction.details.amount + sum((amount for _, amount in found), Decimal(0))
    # Negative when an income was deleted; linking never gives more than the amount.
    if rest < 0:
        parts.append(EntryPart(None, deduction.account_id, rest, count_date))
    return tuple(parts)


def _plain_kind(transaction: Transaction) -> EntryKind:
    return EntryKind.EXPENSE if transaction.details.amount < 0 else EntryKind.INCOME
