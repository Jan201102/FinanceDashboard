"""Links between refunds and the purchases they give back (ANA-5)."""

from collections.abc import Mapping
from decimal import Decimal

from finance_dashboard.backend.application.errors import InvalidInputError
from finance_dashboard.backend.application.ledger_service import (
    LedgerService,
    find_entry,
)
from finance_dashboard.backend.application.ports import Repository
from finance_dashboard.backend.domain.refunds import (
    LinkProblem,
    PurchaseCandidate,
    RefundPart,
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
    LinkProblem.REFUND_HAS_DEDUCTIONS: (
        "Diese Einnahme verringert ein Abzug. Löse zuerst den Abzug, wenn sie eine "
        "Erstattung ist."
    ),
    LinkProblem.NO_PURCHASE: "Wähle mindestens einen Kauf.",
    LinkProblem.PURCHASE_IS_NO_EXPENSE: "Wähle nur Ausgaben, die keine Umbuchung sind.",
    LinkProblem.PURCHASE_IS_LATER: "Die Käufe müssen vor der Erstattung liegen.",
    LinkProblem.INVALID_AMOUNT: (
        "Gib für jeden gewählten Kauf einen Betrag über 0 in ganzen Cent an."
    ),
    LinkProblem.TOO_HIGH: (
        "Ein Teil ist höher als das, was von seinem Kauf noch offen ist."
    ),
    LinkProblem.WRONG_SUM: "Die Teile müssen zusammen die ganze Erstattung ergeben.",
}


class RefundService:
    def __init__(self, ledger: LedgerService, refunds: Repository[RefundPart]) -> None:
        self._ledger = ledger
        self._refunds = refunds

    def candidates(
        self, refund_id: str, include_older: bool = False
    ) -> list[PurchaseCandidate]:
        """Return the purchases that the refund can belong to, the most likely first.

        Raise InvalidInputError if the payment cannot be a refund at all.
        """
        entries = self._ledger.entries()
        refund = find_entry(entries, refund_id)
        if problem := refund_problem(refund):
            raise InvalidInputError(PROBLEM_TEXTS[problem])
        return find_candidates(
            refund, entries, self._ledger.links().refunds, include_older
        )

    def parts_of(self, refund_id: str) -> list[RefundPart]:
        """Return the parts of the refund, without those of deleted purchases."""
        parts = self._ledger.links().refunds
        return [part for part in parts if part.refund_id == refund_id]

    def link(self, refund_id: str, amounts: Mapping[str, Decimal]) -> None:
        """Split the refund between the purchases, by amount per purchase ID.

        Existing parts of the refund are replaced.
        """
        entries = self._ledger.entries()
        problem = link_problem(
            find_entry(entries, refund_id),
            [(find_entry(entries, id_), amount) for id_, amount in amounts.items()],
            remaining_amounts(entries, self._ledger.links().refunds, refund_id),
        )
        if problem is not None:
            raise InvalidInputError(PROBLEM_TEXTS[problem])
        others = [part for part in self._refunds.load() if part.refund_id != refund_id]
        new = [
            RefundPart(refund_id, purchase_id, amount)
            for purchase_id, amount in amounts.items()
        ]
        self._refunds.save([*others, *new])

    def unlink(self, refund_id: str) -> None:
        self._refunds.save(
            part for part in self._refunds.load() if part.refund_id != refund_id
        )
