"""Links between refunds and purchases (ANA-5)."""

from decimal import Decimal

from finance_dashboard.backend.application.errors import InvalidInputError
from finance_dashboard.backend.application.ledger_service import LedgerService
from finance_dashboard.backend.application.ports import Repository
from finance_dashboard.backend.domain.ledger import LedgerEntry
from finance_dashboard.backend.domain.refunds import (
    LinkProblem,
    PurchaseCandidate,
    Refund,
    find_candidates,
    link_problem,
    refund_problem,
    remaining_amounts,
)

PROBLEM_TEXTS = {
    LinkProblem.REFUND_IS_TRANSFER: (
        "Diese Zahlung ist eine Umbuchung. Markiere sie zuerst mit „Keine "
        "Umbuchung“, wenn sie eine Erstattung ist."
    ),
    LinkProblem.REFUND_IS_NO_INCOME: "Eine Erstattung muss eine Einnahme sein.",
    LinkProblem.PURCHASE_IS_NO_EXPENSE: "Wähle eine Ausgabe, die keine Umbuchung ist.",
    LinkProblem.PURCHASE_IS_LATER: "Der Kauf muss vor der Erstattung liegen.",
    LinkProblem.TOO_HIGH: (
        "Die Erstattungen wären höher als der Kauf. Wähle einen anderen Kauf."
    ),
}


class RefundService:
    def __init__(self, ledger: LedgerService, refunds: Repository[Refund]) -> None:
        self._ledger = ledger
        self._refunds = refunds

    def candidates(
        self, refund_id: str, include_older: bool = False
    ) -> list[PurchaseCandidate]:
        """Return the purchases that the refund can belong to, the most likely first.

        Raise InvalidInputError if the payment cannot be a refund at all.
        """
        entries = self._ledger.entries()
        refund = _find(entries, refund_id)
        if problem := refund_problem(refund):
            raise InvalidInputError(PROBLEM_TEXTS[problem])
        return find_candidates(refund, entries, self._refunds.load(), include_older)

    def link(self, refund_id: str, purchase_id: str) -> None:
        """Link a refund to its purchase. An existing link of the refund is replaced."""
        entries = self._ledger.entries()
        refunds = self._refunds.load()
        remaining = remaining_amounts(entries, refunds, refund_id)
        problem = link_problem(
            _find(entries, refund_id),
            _find(entries, purchase_id),
            remaining.get(purchase_id, Decimal(0)),
        )
        if problem is not None:
            raise InvalidInputError(PROBLEM_TEXTS[problem])
        others = [r for r in refunds if r.refund_id != refund_id]
        self._refunds.save([*others, Refund(refund_id, purchase_id)])

    def unlink(self, refund_id: str) -> None:
        self._refunds.save(r for r in self._refunds.load() if r.refund_id != refund_id)


def _find(entries: list[LedgerEntry], transaction_id: str) -> LedgerEntry:
    for entry in entries:
        if entry.transaction.id == transaction_id:
            return entry
    raise InvalidInputError("Den Umsatz gibt es nicht mehr.")
