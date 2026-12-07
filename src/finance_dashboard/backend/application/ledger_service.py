"""Access to the ledger, correction of transfers and settlement dates."""

from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from finance_dashboard.backend.application.errors import InvalidInputError
from finance_dashboard.backend.application.ports import Repository
from finance_dashboard.backend.domain.accounts import Account
from finance_dashboard.backend.domain.categories import Assignment, Category
from finance_dashboard.backend.domain.deductions import (
    DeductionPart,
    parts_by_deduction,
    valid_parts,
)
from finance_dashboard.backend.domain.ledger import (
    EntryKind,
    LedgerEntry,
    SettlementDate,
    create_ledger,
)
from finance_dashboard.backend.domain.refunds import (
    RefundPart,
    resolve_amounts,
    valid_parts as valid_refund_parts,
)
from finance_dashboard.backend.domain.sharing import (
    SELF,
    ExpenseShare,
    Repayment,
    own_amounts,
    refund_parts,
    shares_by_transaction,
)
from finance_dashboard.backend.domain.statements import StatementTransaction
from finance_dashboard.backend.domain.transactions import Transaction
from finance_dashboard.backend.domain.transfers import (
    TransferCorrection,
    find_transfers,
)


@dataclass(frozen=True)
class Links:
    """Everything the user linked to transactions. It beats transfer detection."""

    refunds: tuple[RefundPart, ...]
    """With the amount of every part filled in."""
    shares: Mapping[str, Mapping[str, Decimal]]
    """Shares by purchase ID, then by person ID."""
    repayments: tuple[Repayment, ...]
    deductions: tuple[DeductionPart, ...]
    details: Mapping[str, StatementTransaction]
    """Imported data of every existing transaction, by ID."""

    def ids(self) -> set[str]:
        """Return the IDs of all linked transactions. The only definition of linked."""
        refund_ids = {id_ for refund in self.refunds for id_ in refund.transaction_ids}
        repayment_ids = {repayment.transaction_id for repayment in self.repayments}
        deduction_ids = {
            id_ for part in self.deductions for id_ in part.transaction_ids
        }
        return refund_ids | set(self.shares) | repayment_ids | deduction_ids

    def refund_parts(self) -> dict[tuple[str, str], dict[str, Decimal]]:
        """Split the refunds of shared purchases by person, as sharing.refund_parts.

        The keys are (refund ID, purchase ID).
        """
        details = self.details
        parts = {}
        for purchase_id, people in self.shares.items():
            refunds = sorted(
                (details[r.refund_id].booking_date, r.refund_id, r.amount)
                for r in self.refunds
                if r.purchase_id == purchase_id
            )
            parts |= refund_parts(
                people,
                [((id_, purchase_id), amount) for _, id_, amount in refunds],
            )
        return parts

    def own_refund_parts(self) -> dict[str, list[tuple[str, Decimal]]]:
        """Return the parts of each refund as (purchase ID, own amount), by refund ID.

        Of a shared purchase, only the part of the user counts.
        """
        shared = self.refund_parts()
        result: dict[str, list[tuple[str, Decimal]]] = {}
        for part in self.refunds:
            key = (part.refund_id, part.purchase_id)
            amount = shared[key].get(SELF, Decimal(0)) if key in shared else part.amount
            result.setdefault(part.refund_id, []).append((part.purchase_id, amount))
        return result


class LedgerService:
    def __init__(
        self,
        accounts: Repository[Account],
        transactions: Repository[Transaction],
        transfer_corrections: Repository[TransferCorrection],
        categories: Repository[Category],
        assignments: Repository[Assignment],
        refunds: Repository[RefundPart],
        shares: Repository[ExpenseShare],
        repayments: Repository[Repayment],
        deductions: Repository[DeductionPart],
        settlement_dates: Repository[SettlementDate],
    ) -> None:
        self._accounts = accounts
        self._transactions = transactions
        self._transfer_corrections = transfer_corrections
        self._categories = categories
        self._assignments = assignments
        self._refunds = refunds
        self._shares = shares
        self._repayments = repayments
        self._deductions = deductions
        self._settlement_dates = settlement_dates

    def entries(self, account_ids: Collection[str] | None = None) -> list[LedgerEntry]:
        """Return the entries that count for the given accounts, or for all for None.

        A refund counts for the accounts of its purchases, with only the parts of
        those purchases, and a deduction for that of its incomes, wherever they were
        booked.
        """
        # Transfers can only be detected with the transactions of all accounts.
        transactions = self._transactions.load()
        links = self._links(transactions)
        linked_ids = links.ids()
        transfer_ids = find_transfers(
            self._accounts.load(),
            transactions,
            self._transfer_corrections.load(),
            linked_ids=linked_ids,
        )
        ledger = create_ledger(
            transactions,
            transfer_ids,
            categories=self._assigned_categories(),
            refunds=links.own_refund_parts(),
            own_amounts=own_amounts(links.shares),
            repayment_ids={r.transaction_id for r in links.repayments},
            linked_ids=linked_ids,
            deductions=parts_by_deduction(links.deductions),
            deducted_ids={part.income_id for part in links.deductions},
            settlement_dates={
                s.transaction_id: s.day for s in self._settlement_dates.load()
            },
        )
        if account_ids is None:
            return ledger
        narrowed = (entry.narrowed(account_ids) for entry in ledger)
        return [entry for entry in narrowed if entry is not None]

    def entry(self, transaction_id: str) -> LedgerEntry:
        """Return the entry of a transaction. Raise InvalidInputError if it is gone."""
        return find_entry(self.entries(), transaction_id)

    def set_transfer(self, transaction_ids: Collection[str], is_transfer: bool) -> None:
        """Override the detection for the given transactions (IMP-8)."""
        linked_ids = self._links(self._transactions.load()).ids()
        if is_transfer and not linked_ids.isdisjoint(transaction_ids):
            raise InvalidInputError(
                "Ein verknüpfter Umsatz kann keine Umbuchung sein: eine Erstattung, "
                "ein Kauf mit Erstattung, eine geteilte Ausgabe, eine Rückzahlung, "
                "ein Abzug oder eine Einnahme mit Abzug. Löse zuerst die Verknüpfung."
            )
        others = [
            correction
            for correction in self._transfer_corrections.load()
            if correction.transaction_id not in transaction_ids
        ]
        changed = [TransferCorrection(id_, is_transfer) for id_ in transaction_ids]
        self._transfer_corrections.save([*others, *changed])

    def set_settlement_date(
        self, transaction_ids: Collection[str], day: date | None
    ) -> None:
        """Let the transactions count on the day in analyses, or on their booking
        date again for None (TRA-5). A refund counts on the day of its purchase, so
        it can only be reset. Raise InvalidInputError for a deleted transaction."""
        by_id = {entry.transaction.id: entry for entry in self.entries()}
        if any(id_ not in by_id for id_ in transaction_ids):
            raise InvalidInputError("Den Umsatz gibt es nicht mehr.")
        entries = {id_: by_id[id_] for id_ in transaction_ids}
        if day is not None and any(
            entry.kind is EntryKind.REFUND for entry in entries.values()
        ):
            raise InvalidInputError(
                "Eine Erstattung zählt am Verrechnungsdatum ihres Kaufs. Ändere es "
                "beim Kauf."
            )
        others = [
            s
            for s in self._settlement_dates.load()
            if s.transaction_id not in transaction_ids
        ]
        changed = [
            SettlementDate(id_, day)
            for id_ in transaction_ids
            if day is not None and day != entries[id_].transaction.details.booking_date
        ]
        self._settlement_dates.save([*others, *changed])

    def links(self) -> Links:
        """Return the links set by the user, without those to deleted transactions."""
        return self._links(self._transactions.load())

    def _links(self, transactions: tuple[Transaction, ...]) -> Links:
        details = {transaction.id: transaction.details for transaction in transactions}
        refunds = valid_refund_parts(self._refunds.load(), details)
        refund_amounts = {
            part.refund_id: details[part.refund_id].amount for part in refunds
        }
        return Links(
            refunds=tuple(resolve_amounts(refunds, refund_amounts)),
            shares=shares_by_transaction(
                s for s in self._shares.load() if s.transaction_id in details
            ),
            repayments=tuple(
                r for r in self._repayments.load() if r.transaction_id in details
            ),
            deductions=tuple(valid_parts(self._deductions.load(), details)),
            details=details,
        )

    def _assigned_categories(self) -> dict[str, str]:
        """Return the category by transaction, without categories that do not exist."""
        category_ids = {category.id for category in self._categories.load()}
        return {
            assignment.transaction_id: assignment.category_id
            for assignment in self._assignments.load()
            if assignment.category_id in category_ids
        }


def find_entry(entries: Iterable[LedgerEntry], transaction_id: str) -> LedgerEntry:
    """Return the entry of a transaction. Raise InvalidInputError if it is gone."""
    for entry in entries:
        if entry.transaction.id == transaction_id:
            return entry
    raise InvalidInputError("Den Umsatz gibt es nicht mehr.")
