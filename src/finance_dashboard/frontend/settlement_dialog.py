"""Dialog to let transactions count on another day in analyses (TRA-5)."""

from collections.abc import Sequence

from PySide6.QtWidgets import QWidget

from finance_dashboard.backend.application.errors import InvalidInputError
from finance_dashboard.backend.application.ledger_service import LedgerService
from finance_dashboard.backend.domain.ledger import LedgerEntry
from finance_dashboard.frontend.design.controls import DateEdit, FormField
from finance_dashboard.frontend.design.display import label
from finance_dashboard.frontend.dialogs import FormDialog
from finance_dashboard.frontend.presenters.transactions import describe_payment


class SettlementDialog(FormDialog):
    """Starts at the settlement date of the first entry."""

    def __init__(
        self, ledger: LedgerService, entries: Sequence[LedgerEntry], parent: QWidget
    ) -> None:
        super().__init__("Verrechnungsdatum ändern", "Ändern", parent)
        self._ledger = ledger
        self._ids = [entry.transaction.id for entry in entries]
        self.setMinimumWidth(420)

        self.date_edit = DateEdit()
        self.date_edit.setDate(entries[0].count_date)
        self.date_field = FormField("&Verrechnungsdatum", self.date_edit)
        subject = (
            describe_payment(entries[0])
            if len(entries) == 1
            else f"{len(entries)} Umsätze"
        )
        self.body.addWidget(label(subject, "strong"))
        self.body.addWidget(
            label(
                "Auswertungen und Umschläge zählen den Umsatz an diesem Tag statt am "
                "Buchungstag, z. B. die Miete für den nächsten Monat.",
                "muted",
                wrap=True,
            )
        )
        self.body.addWidget(self.date_field)

    def submit(self) -> None:
        self._ledger.set_settlement_date(self._ids, self.date_edit.date().toPython())

    def clear_errors(self) -> None:
        self.date_field.set_error("")

    def show_error(self, error: InvalidInputError) -> None:
        self.date_field.set_error(str(error))
