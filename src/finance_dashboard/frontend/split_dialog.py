"""Base of the dialogs that split one payment between several earlier ones, as a
refund between purchases (ANA-5) or a deduction between incomes (ANA-8)."""

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from decimal import Decimal

from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QGridLayout,
    QLineEdit,
    QWidget,
)

from finance_dashboard.backend.application.errors import InvalidInputError
from finance_dashboard.backend.application.ports import StorageError
from finance_dashboard.backend.domain.categories import Category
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
from finance_dashboard.frontend.presenters.refunds import (
    CANDIDATE_COLUMNS,
    Candidate,
    CandidateRow,
    create_candidate_rows,
)
from finance_dashboard.frontend.presenters.sharing import share_sum_text
from finance_dashboard.frontend.presenters.transactions import describe_payment
from finance_dashboard.frontend.table import RowTable


@dataclass(frozen=True)
class SplitTexts:
    title: str
    intro: str
    older: str
    """Label of the box that also shows candidates from over a year ago."""
    empty_title: str
    empty_text: str
    chosen: str
    """What each amount belongs to, such as "jeden gewählten Kauf"."""
    nothing_chosen: str
    """Shown below the list while nothing is chosen."""
    no_choice: str
    """Error when the user links without choosing anything."""


class SplitDialog(FormDialog):
    """Lists the candidates with a checkbox each and takes the part of each chosen
    one. A newly chosen candidate gets as much of the rest as it has open."""

    selects_first = False
    """Whether the most likely candidate is chosen if nothing is linked yet."""

    def __init__(
        self,
        texts: SplitTexts,
        payment: LedgerEntry,
        candidates: list[Candidate],
        categories: Iterable[Category],
        parts: Mapping[str, Decimal],
        load: Callable[[bool], list[Candidate]],
        link: Callable[[dict[str, Decimal]], None],
        parent: QWidget,
    ) -> None:
        """Parts are the linked amounts by transaction ID. Load returns the
        candidates, with older ones if asked. Link saves the amounts by ID."""
        super().__init__(texts.title, "Verknüpfen", parent)
        self._texts = texts
        self._load_candidates = load
        self._link = link
        self._total = abs(payment.transaction.details.amount)
        self._categories = list(categories)
        # Every candidate shown so far by ID, in the order of the suggestions. Chosen
        # ones stay chosen when the older ones are hidden again.
        self._known: dict[str, Candidate] = {}
        # Entered amount texts by candidate ID, kept when a candidate is chosen again.
        self._entered = {id_: format_input_amount(a) for id_, a in parts.items()}
        self._amount_edits: dict[str, QLineEdit] = {}
        self.resize(1000, 640)

        self.message_area = MessageArea()
        self.older_box = QCheckBox(texts.older)
        self.table = RowTable(CANDIDATE_COLUMNS, row_id=_row_id, checkable=True)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.enable_sorting()
        self.amounts_widget = QWidget()
        self.amounts_grid = QGridLayout(self.amounts_widget)
        self.amounts_grid.setContentsMargins(0, 0, 0, 0)
        self.amounts_grid.setHorizontalSpacing(Space.M)
        self.amounts_field = FormField("Aufteilung", self.amounts_widget)
        self.sum_label = label("", "caption", wrap=True)

        self.body.addWidget(label(describe_payment(payment), "strong"))
        self.body.addWidget(label(texts.intro, "muted", wrap=True))
        self.body.addWidget(self.older_box)
        self.body.addWidget(self.message_area)
        self.body.addWidget(self.table, 1)
        self.body.addWidget(self.amounts_field)
        self.body.addWidget(self.sum_label)

        # Linked candidates can be older than the suggestion period.
        shown_ids = {_candidate_id(candidate) for candidate in candidates}
        if not shown_ids.issuperset(self._entered):
            self.older_box.setChecked(True)
            self._load(True)
        else:
            self._show(candidates)
        if self._entered:
            self.table.set_checked(self._entered)
        elif self.selects_first and self.table.rows():
            self.table.set_checked({self.table.rows()[0].id})
        self.table.checked_changed.connect(self._show_amounts)
        self.older_box.toggled.connect(self._load)
        self._show_amounts()

    def submit(self) -> None:
        amounts = self._entered_amounts()
        if not amounts:
            raise InvalidInputError(self._texts.no_choice)
        # The sum text says what is missing, which is more helpful than the message
        # of the service.
        if None in amounts.values() or sum(amounts.values()) != self._total:
            raise InvalidInputError(self._sum_text(amounts))
        self._link(amounts)

    def clear_errors(self) -> None:
        self.amounts_field.set_error("")

    def show_error(self, error: InvalidInputError) -> None:
        self.amounts_field.set_error(str(error))

    def _load(self, include_older: bool) -> None:
        try:
            candidates = self._load_candidates(include_older)
        except (InvalidInputError, StorageError) as error:
            self.message_area.show_message(Level.ERROR, str(error))
            return
        self._show(candidates)

    def _show(self, candidates: list[Candidate]) -> None:
        self._known.update((_candidate_id(c), c) for c in candidates)
        self.table.set_rows(create_candidate_rows(candidates, self._categories))
        self.message_area.clear()
        if not candidates:
            texts = self._texts
            self.message_area.show_message(
                Level.INFO, texts.empty_title, texts.empty_text
            )

    def _chosen(self) -> list[Candidate]:
        """Return the chosen candidates in the order of the suggestions, so that the
        amounts do not move when the table is sorted."""
        chosen_ids = self.table.checked_ids()
        return [c for id_, c in self._known.items() if id_ in chosen_ids]

    def _show_amounts(self) -> None:
        for id_, edit in self._amount_edits.items():
            self._entered[id_] = edit.text()
        while self.amounts_grid.count():
            self.amounts_grid.takeAt(0).widget().deleteLater()
        self._amount_edits.clear()
        chosen = self._chosen()
        assigned = sum(
            (
                parse_amount(self._entered[_candidate_id(c)]) or Decimal(0)
                for c in chosen
                if _candidate_id(c) in self._entered
            ),
            Decimal(0),
        )
        for row, candidate in enumerate(chosen):
            id_ = _candidate_id(candidate)
            if id_ not in self._entered:
                prefill = min(candidate.remaining, self._total - assigned)
                self._entered[id_] = format_input_amount(prefill) if prefill > 0 else ""
                assigned += max(prefill, Decimal(0))
            description = describe_payment(candidate.entry)
            edit = QLineEdit(self._entered[id_])
            edit.setPlaceholderText("0,00")
            edit.setAccessibleName(f"Teil von {description}")
            edit.textChanged.connect(self._update_sum)
            self.amounts_grid.addWidget(label(description), row, 0)
            self.amounts_grid.addWidget(edit, row, 1)
            self._amount_edits[id_] = edit
        self._update_sum()

    def _entered_amounts(self) -> dict[str, Decimal | None]:
        return {
            id_: parse_amount(edit.text()) for id_, edit in self._amount_edits.items()
        }

    def _sum_text(self, amounts: Mapping[str, Decimal | None]) -> str:
        return share_sum_text(amounts, self._total, self._texts.chosen)

    def _update_sum(self) -> None:
        amounts = self._entered_amounts()
        self.sum_label.setText(
            self._sum_text(amounts) if amounts else self._texts.nothing_chosen
        )
        self.action_button.setEnabled(bool(amounts))


def _candidate_id(candidate: Candidate) -> str:
    return candidate.entry.transaction.id


def _row_id(row: CandidateRow) -> str:
    return row.id
