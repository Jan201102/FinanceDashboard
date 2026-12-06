"""Dialog to link a refund to the purchases it gives back (ANA-5)."""

from collections.abc import Iterable, Sequence
from functools import partial

from PySide6.QtWidgets import QWidget

from finance_dashboard.backend.application.refund_service import (
    PROBLEM_TEXTS,
    RefundService,
)
from finance_dashboard.backend.domain.categories import Category
from finance_dashboard.backend.domain.ledger import LedgerEntry
from finance_dashboard.backend.domain.refunds import (
    LinkProblem,
    PurchaseCandidate,
    RefundPart,
)
from finance_dashboard.frontend.split_dialog import SplitDialog, SplitTexts

TEXTS = SplitTexts(
    title="Erstattung verknüpfen",
    intro=(
        "Wähle die Käufe, die diese Zahlung erstattet, zum Beispiel mehrere "
        "Arztrechnungen, die deine Versicherung auf einmal erstattet. Jeder Teil "
        "verringert die Ausgaben der Kategorie seines Kaufs im Monat des Kaufs."
    ),
    older="Auch Käufe zeigen, die über ein Jahr zurückliegen",
    empty_title="Kein passender Kauf gefunden",
    empty_text="Infrage kommen Ausgaben vor der Erstattung, von denen noch etwas "
    "offen ist.",
    chosen="jeden gewählten Kauf",
    nothing_chosen="Wähle in der Liste die Käufe, die die Zahlung erstattet.",
    no_choice=PROBLEM_TEXTS[LinkProblem.NO_PURCHASE],
)


class RefundDialog(SplitDialog):
    """Lists the purchases the refund can belong to, the most likely first, and
    takes the part of each chosen one."""

    selects_first = True

    def __init__(
        self,
        service: RefundService,
        refund: LedgerEntry,
        candidates: list[PurchaseCandidate],
        categories: Iterable[Category],
        parts: Sequence[RefundPart],
        parent: QWidget,
    ) -> None:
        refund_id = refund.transaction.id
        super().__init__(
            TEXTS,
            refund,
            candidates,
            categories,
            {
                part.purchase_id: part.amount
                for part in parts
                if part.amount is not None
            },
            partial(service.candidates, refund_id),
            partial(service.link, refund_id),
            parent,
        )
