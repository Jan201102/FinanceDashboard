"""Dialog to count an incoming payment as repayment of a person (GRP-4)."""

from PySide6.QtWidgets import QWidget

from finance_dashboard.backend.application.errors import InvalidInputError
from finance_dashboard.backend.application.sharing_service import (
    GroupDetails,
    SharingService,
)
from finance_dashboard.backend.domain.ledger import LedgerEntry
from finance_dashboard.backend.domain.sharing import Repayment
from finance_dashboard.frontend.design.controls import ComboBox, FormField
from finance_dashboard.frontend.design.display import label
from finance_dashboard.frontend.dialogs import FormDialog
from finance_dashboard.frontend.presenters.transactions import describe_payment


class RepaymentDialog(FormDialog):
    """Offers only groups with people."""

    def __init__(
        self,
        service: SharingService,
        entry: LedgerEntry,
        groups: list[GroupDetails],
        existing: Repayment | None,
        parent: QWidget,
    ) -> None:
        super().__init__("Rückzahlung zuordnen", "Zuordnen", parent)
        self._service = service
        self._transaction_id = entry.transaction.id
        self._groups = [details for details in groups if details.people]
        self.setMinimumWidth(420)

        self.group_box = ComboBox()
        for details in self._groups:
            self.group_box.addItem(details.group.name, details.group.id)
        self.person_box = ComboBox()
        self.person_field = FormField("&Person", self.person_box)
        self.body.addWidget(label(describe_payment(entry), "strong"))
        self.body.addWidget(
            label(
                "Die Zahlung verringert, was die Person dir schuldet. Sie zählt nicht "
                "als Einnahme.",
                "muted",
                wrap=True,
            )
        )
        self.body.addWidget(FormField("&Gruppe", self.group_box))
        self.body.addWidget(self.person_field)
        self.group_box.currentIndexChanged.connect(self._show_people)
        if existing:
            self.group_box.setCurrentIndex(self.group_box.findData(existing.group_id))
        self._show_people()
        if existing:
            self.person_box.setCurrentIndex(
                self.person_box.findData(existing.person_id)
            )

    def submit(self) -> None:
        self._service.repay(
            self._transaction_id,
            self.group_box.currentData(),
            self.person_box.currentData(),
        )

    def clear_errors(self) -> None:
        self.person_field.set_error("")

    def show_error(self, error: InvalidInputError) -> None:
        self.person_field.set_error(str(error))

    def _show_people(self) -> None:
        self.person_box.clear()
        for person in self._groups[max(self.group_box.currentIndex(), 0)].people:
            self.person_box.addItem(person.name, person.id)
