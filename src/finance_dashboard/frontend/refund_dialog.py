"""Dialog to link a refund to its purchase (ANA-5)."""

from PySide6.QtWidgets import QAbstractItemView, QCheckBox, QWidget

from finance_dashboard.backend.application.errors import InvalidInputError
from finance_dashboard.backend.application.ports import StorageError
from finance_dashboard.backend.application.refund_service import RefundService
from finance_dashboard.backend.domain.ledger import LedgerEntry
from finance_dashboard.backend.domain.refunds import PurchaseCandidate
from finance_dashboard.frontend.design.display import Level, label
from finance_dashboard.frontend.dialogs import ActionDialog, show_problem
from finance_dashboard.frontend.message_area import MessageArea
from finance_dashboard.frontend.presenters.refunds import CANDIDATE_COLUMNS
from finance_dashboard.frontend.presenters.transactions import describe_payment
from finance_dashboard.frontend.table import RowTable


class RefundDialog(ActionDialog):
    """Lists the purchases the refund can belong to, the most likely first."""

    def __init__(
        self,
        service: RefundService,
        refund: LedgerEntry,
        candidates: list[PurchaseCandidate],
        parent: QWidget,
    ) -> None:
        super().__init__("Erstattung verknüpfen", "Verknüpfen", parent)
        self._service = service
        self._refund_id = refund.transaction.id
        self.resize(820, 520)

        self.message_area = MessageArea()
        self.older_box = QCheckBox("Auch Käufe zeigen, die über ein Jahr zurückliegen")
        self.table = RowTable(CANDIDATE_COLUMNS)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.body.addWidget(label(describe_payment(refund), "strong"))
        self.body.addWidget(
            label(
                "Wähle den Kauf, den diese Zahlung erstattet. Sie verringert dann die "
                "Ausgaben seiner Kategorie im Monat der Erstattung.",
                "muted",
                wrap=True,
            )
        )
        self.body.addWidget(self.older_box)
        self.body.addWidget(self.message_area)
        self.body.addWidget(self.table, 1)
        self.table.selectionModel().selectionChanged.connect(self._update_button)
        self.table.doubleClicked.connect(self.accept)
        self.older_box.toggled.connect(self._load)
        self._show(candidates)

    def _load(self, include_older: bool) -> None:
        try:
            candidates = self._service.candidates(self._refund_id, include_older)
        except (InvalidInputError, StorageError) as error:
            self.message_area.show_message(Level.ERROR, str(error))
            return
        self._show(candidates)

    def _show(self, candidates: list[PurchaseCandidate]) -> None:
        self.table.set_rows(candidates)
        self.message_area.clear()
        if candidates:
            self.table.selectRow(0)
        else:
            self.message_area.show_message(
                Level.INFO,
                "Kein passender Kauf gefunden",
                "Infrage kommen Ausgaben vor der Erstattung, bei denen noch mindestens "
                "so viel offen ist.",
            )
        self._update_button()

    def accept(self) -> None:
        selected = self.table.selected_rows()
        if not selected:
            return
        try:
            self._service.link(self._refund_id, selected[0].entry.transaction.id)
        except InvalidInputError as error:
            self.message_area.show_message(Level.ERROR, str(error))
        except StorageError as error:
            show_problem(self, str(error))
        else:
            super().accept()

    def _update_button(self) -> None:
        self.action_button.setEnabled(bool(self.table.selected_rows()))
