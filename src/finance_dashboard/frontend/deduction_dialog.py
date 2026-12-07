"""Dialog to link a deduction to the incomes it reduces (ANA-8)."""

from collections.abc import Iterable, Sequence
from functools import partial

from PySide6.QtWidgets import QWidget

from finance_dashboard.backend.application.deduction_service import (
    PROBLEM_TEXTS,
    DeductionService,
)
from finance_dashboard.backend.domain.categories import Category
from finance_dashboard.backend.domain.deductions import (
    DeductionPart,
    DeductionProblem,
    IncomeCandidate,
)
from finance_dashboard.backend.domain.ledger import LedgerEntry
from finance_dashboard.frontend.split_dialog import SplitDialog, SplitTexts

TEXTS = SplitTexts(
    title="Abzug verknüpfen",
    intro=(
        "Wähle die Einnahmen, von denen du mit dieser Zahlung etwas weitergibst oder "
        "zurückzahlst. Sie zählt dann nicht als Ausgabe, sondern verringert dein "
        "Einkommen im Monat des Abzugs."
    ),
    older="Auch Einnahmen zeigen, die über ein Jahr zurückliegen",
    empty_title="Keine passende Einnahme gefunden",
    empty_text="Infrage kommen Einnahmen vor dem Abzug, von denen noch etwas offen ist.",
    chosen="jede gewählte Einnahme",
    nothing_chosen="Wähle in der Liste die Einnahmen, die der Abzug verringert.",
    no_choice=PROBLEM_TEXTS[DeductionProblem.NO_INCOME],
)


class DeductionDialog(SplitDialog):
    """Lists the incomes the deduction can reduce and takes the part of each."""

    def __init__(
        self,
        service: DeductionService,
        deduction: LedgerEntry,
        candidates: list[IncomeCandidate],
        categories: Iterable[Category],
        parts: Sequence[DeductionPart],
        parent: QWidget,
    ) -> None:
        deduction_id = deduction.transaction.id
        super().__init__(
            TEXTS,
            deduction,
            candidates,
            categories,
            {part.income_id: part.amount for part in parts},
            partial(service.candidates, deduction_id),
            partial(service.link, deduction_id),
            parent,
        )
