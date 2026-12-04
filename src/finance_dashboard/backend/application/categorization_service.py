"""Categories of transactions, set by the user or by an algorithm."""

from collections.abc import Collection, Sequence

from finance_dashboard.backend.application.errors import InvalidInputError
from finance_dashboard.backend.application.ledger_service import LedgerService
from finance_dashboard.backend.application.ports import (
    CategorizationAlgorithm,
    Repository,
)
from finance_dashboard.backend.application.settings import Settings
from finance_dashboard.backend.domain.categories import Assignment, Category
from finance_dashboard.backend.domain.transactions import LabeledTransaction

ACTIVE_ALGORITHM = "categorization_algorithm"


class CategorizationService:
    """The first algorithm is active until the user chooses another one."""

    def __init__(
        self,
        algorithms: Sequence[CategorizationAlgorithm],
        ledger: LedgerService,
        categories: Repository[Category],
        assignments: Repository[Assignment],
        settings: Settings,
    ) -> None:
        self.algorithms = tuple(algorithms)
        self._ledger = ledger
        self._categories = categories
        self._assignments = assignments
        self._settings = settings

    def active_algorithm(self) -> CategorizationAlgorithm:
        active_id = self._settings.get(ACTIVE_ALGORITHM)
        return next(
            (a for a in self.algorithms if a.id == active_id), self.algorithms[0]
        )

    def choose_algorithm(self, algorithm_id: str) -> None:
        """Use another algorithm, which learns from all categories set by hand."""
        self._settings.set(ACTIVE_ALGORITHM, algorithm_id)
        self.categorize_unassigned()

    def set_category(
        self, transaction_ids: Collection[str], category_id: str | None
    ) -> None:
        """Set the category by hand and let the algorithm learn from it (ALG-3).

        None makes the transactions unassigned. The algorithm then leaves them alone.
        """
        if category_id is not None and category_id not in {
            category.id for category in self._categories.load()
        }:
            raise InvalidInputError("Die Kategorie gibt es nicht mehr.")
        changed = [Assignment(id_, category_id or "", True) for id_ in transaction_ids]
        self._replace_assignments(changed)
        self.categorize_unassigned()

    def categorize_unassigned(self) -> None:
        """Apply the active algorithm. It never changes an existing category (ALG-4)."""
        entries = self._ledger.entries()
        manual_ids = {a.transaction_id for a in self._assignments.load() if a.is_manual}
        examples = [
            LabeledTransaction(entry.transaction, entry.category_id)
            for entry in entries
            if entry.accepts_category
            and entry.category_id is not None
            and entry.transaction.id in manual_ids
        ]
        categorizer = self.active_algorithm().train(examples)
        suggested = [
            Assignment(entry.transaction.id, category_id, False)
            for entry in entries
            if entry.is_unassigned and entry.transaction.id not in manual_ids
            if (category_id := categorizer.suggest(entry.transaction)) is not None
        ]
        if suggested:
            self._replace_assignments(suggested)

    def _replace_assignments(self, changed: Collection[Assignment]) -> None:
        changed_ids = {assignment.transaction_id for assignment in changed}
        others = [
            assignment
            for assignment in self._assignments.load()
            if assignment.transaction_id not in changed_ids
        ]
        self._assignments.save([*others, *changed])
