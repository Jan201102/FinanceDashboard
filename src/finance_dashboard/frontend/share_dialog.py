"""Dialog to share an outgoing payment with people of a group (GRP-2, GRP-3)."""

from collections.abc import Sequence
from decimal import Decimal

from PySide6.QtWidgets import QCheckBox, QGridLayout, QLineEdit, QWidget

from finance_dashboard.backend.application.errors import InvalidInputError
from finance_dashboard.backend.application.sharing_service import (
    SELF_NAME,
    GroupDetails,
    SharingService,
)
from finance_dashboard.backend.domain.ledger import LedgerEntry
from finance_dashboard.backend.domain.sharing import SELF, ExpenseShare, split_equally
from finance_dashboard.frontend.design.controls import (
    ComboBox,
    FormField,
    SegmentedControl,
)
from finance_dashboard.frontend.design.display import label
from finance_dashboard.frontend.design.tokens import Space
from finance_dashboard.frontend.dialogs import FormDialog
from finance_dashboard.frontend.presenters.formatting import (
    format_input_amount,
    parse_amount,
)
from finance_dashboard.frontend.presenters.sharing import share_sum_text
from finance_dashboard.frontend.presenters.transactions import describe_payment

EQUALLY, BY_AMOUNT = 0, 1


class ShareDialog(FormDialog):
    """Shows the people of the chosen group, the user first."""

    def __init__(
        self,
        service: SharingService,
        entry: LedgerEntry,
        groups: Sequence[GroupDetails],
        shares: Sequence[ExpenseShare],
        parent: QWidget,
    ) -> None:
        super().__init__("Ausgabe teilen", "Teilen", parent)
        self._service = service
        self._transaction_id = entry.transaction.id
        self._total = -entry.transaction.details.amount
        self._groups = groups
        self._existing = {share.person_id: share.amount for share in shares}
        self._existing_group_id = shares[0].group_id if shares else None
        self._boxes: dict[str, QCheckBox] = {}
        self._amount_edits: dict[str, QLineEdit] = {}
        self.setMinimumWidth(460)

        self.group_box = ComboBox()
        for details in groups:
            self.group_box.addItem(details.group.name, details.group.id)
        if shares:
            self.group_box.setCurrentIndex(self.group_box.findData(shares[0].group_id))
        self.mode_control = SegmentedControl(
            ["Gleich aufteilen", "Beträge eingeben"],
            BY_AMOUNT if shares and _is_uneven(shares, self._total) else EQUALLY,
        )
        self.people_widget = QWidget()
        self.people_grid = QGridLayout(self.people_widget)
        self.people_grid.setContentsMargins(0, 0, 0, 0)
        self.people_grid.setHorizontalSpacing(Space.M)
        self.sum_label = label("", "caption", wrap=True)
        self.people_field = FormField("Wer teilt sich die Ausgabe?", self.people_widget)
        self.amounts_field = FormField("Aufteilung", self.mode_control)

        self.body.addWidget(label(describe_payment(entry), "strong"))
        self.body.addWidget(FormField("&Gruppe", self.group_box))
        self.body.addWidget(self.amounts_field)
        self.body.addWidget(self.people_field)
        self.body.addWidget(self.sum_label)

        self.group_box.currentIndexChanged.connect(self._show_people)
        self.mode_control.changed.connect(lambda _: self._update())
        self._show_people()

    def chosen_ids(self) -> list[str]:
        return [id_ for id_, box in self._boxes.items() if box.isChecked()]

    def submit(self) -> None:
        amounts = None
        if not self.chosen_ids():
            raise InvalidInputError("Wähle mindestens eine Person.", "people")
        if self.mode_control.selected() == BY_AMOUNT:
            parts = self._entered_amounts()
            # The sum text says what is missing, which is more helpful than the
            # message of the service.
            if None in parts.values() or sum(parts.values()) != self._total:
                raise InvalidInputError(share_sum_text(parts, self._total), "amounts")
            amounts = parts
        self._service.share(
            self._transaction_id,
            self.group_box.currentData(),
            self.chosen_ids(),
            amounts,
        )

    def clear_errors(self) -> None:
        self.people_field.set_error("")
        self.amounts_field.set_error("")

    def show_error(self, error: InvalidInputError) -> None:
        field = self.people_field if error.field == "people" else self.amounts_field
        field.set_error(str(error))

    def _show_people(self) -> None:
        while self.people_grid.count():
            self.people_grid.takeAt(0).widget().deleteLater()
        self._boxes.clear()
        self._amount_edits.clear()
        details = self._groups[max(self.group_box.currentIndex(), 0)]
        people = [(SELF, SELF_NAME), *((p.id, p.name) for p in details.people)]
        # The existing shares belong to one group only.
        existing = self._existing if details.group.id == self._existing_group_id else {}
        for row, (person_id, name) in enumerate(people):
            box = QCheckBox(name.replace("&", "&&"))
            box.setChecked(not existing or person_id in existing)
            amount = existing.get(person_id)
            edit = QLineEdit(format_input_amount(amount) if amount is not None else "")
            edit.setPlaceholderText("0,00")
            edit.setAccessibleName(f"Anteil von {name}")
            box.toggled.connect(self._update)
            edit.textChanged.connect(self._update)
            self.people_grid.addWidget(box, row, 0)
            self.people_grid.addWidget(edit, row, 1)
            self._boxes[person_id] = box
            self._amount_edits[person_id] = edit
        self._update()

    def _entered_amounts(self) -> dict[str, Decimal | None]:
        return {
            id_: parse_amount(self._amount_edits[id_].text())
            for id_ in self.chosen_ids()
        }

    def _update(self) -> None:
        by_amount = self.mode_control.selected() == BY_AMOUNT
        for person_id, edit in self._amount_edits.items():
            edit.setEnabled(by_amount and self._boxes[person_id].isChecked())
        if by_amount:
            self.sum_label.setText(share_sum_text(self._entered_amounts(), self._total))
        else:
            count = len(self.chosen_ids())
            self.sum_label.setText(
                "Jede gewählte Person zahlt den gleichen Teil, auf den Cent genau."
                if count
                else "Wähle mindestens eine Person."
            )


def _is_uneven(shares: Sequence[ExpenseShare], total: Decimal) -> bool:
    """Whether the shares differ from an equal split, also by a single cent."""
    return [share.amount for share in shares] != split_equally(total, len(shares))
