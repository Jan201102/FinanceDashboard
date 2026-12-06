"""Dialog to link a deduction to the incomes it reduces (ANA-8)."""

from collections.abc import Sequence
from decimal import Decimal

from PySide6.QtCore import QItemSelection, QItemSelectionModel
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QGridLayout,
    QLineEdit,
    QWidget,
)

from finance_dashboard.backend.application.deduction_service import (
    PROBLEM_TEXTS,
    DeductionService,
)
from finance_dashboard.backend.application.errors import InvalidInputError
from finance_dashboard.backend.application.ports import StorageError
from finance_dashboard.backend.domain.deductions import (
    DeductionPart,
    DeductionProblem,
    IncomeCandidate,
)
from finance_dashboard.backend.domain.ledger import LedgerEntry
from finance_dashboard.frontend.design.controls import FormField
from finance_dashboard.frontend.design.display import Level, label
from finance_dashboard.frontend.design.tokens import Space
from finance_dashboard.frontend.dialogs import FormDialog
from finance_dashboard.frontend.message_area import MessageArea
from finance_dashboard.frontend.presenters.formatting import (
    format_input_amount,
    parse_amount,
)
from finance_dashboard.frontend.presenters.refunds import CANDIDATE_COLUMNS
from finance_dashboard.frontend.presenters.sharing import share_sum_text
from finance_dashboard.frontend.presenters.transactions import describe_payment
from finance_dashboard.frontend.table import RowTable

CHOSEN = "Einnahme"


class DeductionDialog(FormDialog):
    """Lists the incomes the deduction can reduce and takes the part of each chosen
    one. A newly chosen income gets as much of the rest as it has open."""

    def __init__(
        self,
        service: DeductionService,
        deduction: LedgerEntry,
        candidates: list[IncomeCandidate],
        parts: Sequence[DeductionPart],
        parent: QWidget,
    ) -> None:
        super().__init__("Abzug verknüpfen", "Verknüpfen", parent)
        self._service = service
        self._deduction_id = deduction.transaction.id
        self._total = -deduction.transaction.details.amount
        # Entered texts by income ID, kept when an income is chosen again.
        self._texts = {
            part.income_id: format_input_amount(part.amount) for part in parts
        }
        self._amount_edits: dict[str, QLineEdit] = {}
        self.resize(820, 640)

        self.message_area = MessageArea()
        self.older_box = QCheckBox(
            "Auch Einnahmen zeigen, die über ein Jahr zurückliegen"
        )
        self.table = RowTable(CANDIDATE_COLUMNS, row_id=_income_id)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.MultiSelection)
        self.amounts_widget = QWidget()
        self.amounts_grid = QGridLayout(self.amounts_widget)
        self.amounts_grid.setContentsMargins(0, 0, 0, 0)
        self.amounts_grid.setHorizontalSpacing(Space.M)
        self.amounts_field = FormField("Aufteilung", self.amounts_widget)
        self.sum_label = label("", "caption", wrap=True)

        self.body.addWidget(label(describe_payment(deduction), "strong"))
        self.body.addWidget(
            label(
                "Wähle die Einnahmen, von denen du mit dieser Zahlung etwas "
                "weitergibst oder zurückzahlst. Sie zählt dann nicht als Ausgabe, "
                "sondern verringert dein Einkommen im Monat des Abzugs.",
                "muted",
                wrap=True,
            )
        )
        self.body.addWidget(self.older_box)
        self.body.addWidget(self.message_area)
        self.body.addWidget(self.table, 1)
        self.body.addWidget(self.amounts_field)
        self.body.addWidget(self.sum_label)

        # Linked incomes can be older than the suggestion period.
        shown_ids = {_income_id(candidate) for candidate in candidates}
        if not shown_ids.issuperset(self._texts):
            self.older_box.setChecked(True)
            self._load(True)
        else:
            self._show(candidates)
        self._select(set(self._texts))
        self.table.selectionModel().selectionChanged.connect(self._show_amounts)
        self.older_box.toggled.connect(self._load)
        self._show_amounts()

    def submit(self) -> None:
        amounts = self._entered_amounts()
        if not amounts:
            raise InvalidInputError(PROBLEM_TEXTS[DeductionProblem.NO_INCOME])
        # The sum text says what is missing, which is more helpful than the message
        # of the service.
        if None in amounts.values() or sum(amounts.values()) != self._total:
            raise InvalidInputError(share_sum_text(amounts, self._total, CHOSEN))
        self._service.link(self._deduction_id, amounts)

    def clear_errors(self) -> None:
        self.amounts_field.set_error("")

    def show_error(self, error: InvalidInputError) -> None:
        self.amounts_field.set_error(str(error))

    def _load(self, include_older: bool) -> None:
        try:
            candidates = self._service.candidates(self._deduction_id, include_older)
        except (InvalidInputError, StorageError) as error:
            self.message_area.show_message(Level.ERROR, str(error))
            return
        self._show(candidates)

    def _show(self, candidates: list[IncomeCandidate]) -> None:
        self.table.set_rows(candidates)
        self.message_area.clear()
        if not candidates:
            self.message_area.show_message(
                Level.INFO,
                "Keine passende Einnahme gefunden",
                "Infrage kommen Einnahmen vor dem Abzug, von denen noch etwas offen "
                "ist.",
            )

    def _select(self, income_ids: set[str]) -> None:
        selection = QItemSelection()
        for position, candidate in enumerate(self.table.rows()):
            if _income_id(candidate) in income_ids:
                index = self.table.model().index(position, 0)
                selection.select(index, index)
        flags = QItemSelectionModel.SelectionFlag
        self.table.selectionModel().select(selection, flags.Select | flags.Rows)

    def _chosen(self) -> list[IncomeCandidate]:
        """Return the chosen incomes in the order of the table."""
        chosen_ids = {_income_id(row) for row in self.table.selected_rows()}
        return [row for row in self.table.rows() if _income_id(row) in chosen_ids]

    def _show_amounts(self) -> None:
        for income_id, edit in self._amount_edits.items():
            self._texts[income_id] = edit.text()
        while self.amounts_grid.count():
            self.amounts_grid.takeAt(0).widget().deleteLater()
        self._amount_edits.clear()
        chosen = self._chosen()
        assigned = sum(
            (
                parse_amount(self._texts[_income_id(c)]) or Decimal(0)
                for c in chosen
                if _income_id(c) in self._texts
            ),
            Decimal(0),
        )
        for row, candidate in enumerate(chosen):
            income_id = _income_id(candidate)
            if income_id not in self._texts:
                prefill = min(candidate.remaining, self._total - assigned)
                self._texts[income_id] = (
                    format_input_amount(prefill) if prefill > 0 else ""
                )
                assigned += max(prefill, Decimal(0))
            description = describe_payment(candidate.entry)
            edit = QLineEdit(self._texts[income_id])
            edit.setPlaceholderText("0,00")
            edit.setAccessibleName(f"Teil von {description}")
            edit.textChanged.connect(self._update_sum)
            self.amounts_grid.addWidget(label(description), row, 0)
            self.amounts_grid.addWidget(edit, row, 1)
            self._amount_edits[income_id] = edit
        self._update_sum()

    def _entered_amounts(self) -> dict[str, Decimal | None]:
        return {
            income_id: parse_amount(edit.text())
            for income_id, edit in self._amount_edits.items()
        }

    def _update_sum(self) -> None:
        amounts = self._entered_amounts()
        self.sum_label.setText(
            share_sum_text(amounts, self._total, CHOSEN)
            if amounts
            else "Wähle in der Liste die Einnahmen, die der Abzug verringert."
        )
        self.action_button.setEnabled(bool(amounts))


def _income_id(candidate: IncomeCandidate) -> str:
    return candidate.entry.transaction.id
