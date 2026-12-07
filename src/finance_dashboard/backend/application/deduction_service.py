"""Links between deductions and the incomes they reduce (ANA-8)."""

from collections.abc import Mapping
from decimal import Decimal

from finance_dashboard.backend.application.errors import InvalidInputError
from finance_dashboard.backend.application.ledger_service import (
    LedgerService,
    find_entry,
)
from finance_dashboard.backend.application.ports import Repository
from finance_dashboard.backend.domain.deductions import (
    DeductionPart,
    DeductionProblem,
    IncomeCandidate,
    deduction_problem,
    find_candidates,
    link_problem,
    remaining_incomes,
)

PROBLEM_TEXTS = {
    DeductionProblem.DEDUCTION_IS_TRANSFER: (
        "Diese Zahlung ist eine Umbuchung. Markiere sie zuerst mit „Keine "
        "Umbuchung“, wenn sie ein Abzug ist."
    ),
    DeductionProblem.DEDUCTION_IS_NO_EXPENSE: (
        "Ein Abzug muss eine Ausgabe sein, die nicht geteilt und nicht erstattet ist."
    ),
    DeductionProblem.NO_INCOME: "Wähle mindestens eine Einnahme.",
    DeductionProblem.INCOME_IS_NO_INCOME: (
        "Wähle nur Einnahmen, die keine Umbuchung, Erstattung oder Rückzahlung sind."
    ),
    DeductionProblem.INCOME_IS_LATER: "Die Einnahmen müssen vor dem Abzug liegen.",
    DeductionProblem.OTHER_ACCOUNT: "Wähle nur Einnahmen von einem Konto.",
    DeductionProblem.INVALID_AMOUNT: (
        "Gib für jede gewählte Einnahme einen Betrag über 0 in ganzen Cent an."
    ),
    DeductionProblem.TOO_HIGH: (
        "Ein Teil ist höher als das, was von seiner Einnahme noch offen ist."
    ),
    DeductionProblem.WRONG_SUM: "Die Teile müssen zusammen den ganzen Abzug ergeben.",
}


class DeductionService:
    def __init__(
        self, ledger: LedgerService, deductions: Repository[DeductionPart]
    ) -> None:
        self._ledger = ledger
        self._deductions = deductions

    def candidates(
        self, deduction_id: str, include_older: bool = False
    ) -> list[IncomeCandidate]:
        """Return the incomes that the deduction can reduce, the most likely first.

        Raise InvalidInputError if the payment cannot be a deduction at all.
        """
        entries = self._ledger.entries()
        deduction = find_entry(entries, deduction_id)
        if problem := deduction_problem(deduction):
            raise InvalidInputError(PROBLEM_TEXTS[problem])
        return find_candidates(
            deduction, entries, self._ledger.links().deductions, include_older
        )

    def parts_of(self, deduction_id: str) -> list[DeductionPart]:
        """Return the parts of the deduction, without those of deleted incomes."""
        parts = self._ledger.links().deductions
        return [part for part in parts if part.deduction_id == deduction_id]

    def link(self, deduction_id: str, amounts: Mapping[str, Decimal]) -> None:
        """Split the deduction between the incomes, by amount per income ID.

        Existing parts of the deduction are replaced.
        """
        entries = self._ledger.entries()
        parts = self._deductions.load()
        problem = link_problem(
            find_entry(entries, deduction_id),
            [(find_entry(entries, id_), amount) for id_, amount in amounts.items()],
            remaining_incomes(entries, parts, deduction_id),
        )
        if problem is not None:
            raise InvalidInputError(PROBLEM_TEXTS[problem])
        others = [part for part in parts if part.deduction_id != deduction_id]
        new = [
            DeductionPart(deduction_id, income_id, amount)
            for income_id, amount in amounts.items()
        ]
        self._deductions.save([*others, *new])

    def unlink(self, deduction_id: str) -> None:
        self._deductions.save(
            part
            for part in self._deductions.load()
            if part.deduction_id != deduction_id
        )
