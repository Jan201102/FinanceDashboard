"""Menu of the actions that link or mark selected transactions."""

from collections.abc import Callable
from functools import partial

from PySide6.QtCore import Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QDialog

from finance_dashboard.backend.application.category_service import CategoryService
from finance_dashboard.backend.application.deduction_service import DeductionService
from finance_dashboard.backend.application.errors import InvalidInputError
from finance_dashboard.backend.application.ledger_service import LedgerService
from finance_dashboard.backend.application.ports import StorageError
from finance_dashboard.backend.application.refund_service import RefundService
from finance_dashboard.backend.application.sharing_service import SharingService
from finance_dashboard.backend.domain.ledger import EntryKind, LedgerEntry
from finance_dashboard.frontend.deduction_dialog import DeductionDialog
from finance_dashboard.frontend.design.controls import Button, Menu
from finance_dashboard.frontend.design.theme import set_icon
from finance_dashboard.frontend.dialogs import run_dialog, show_problem, try_action
from finance_dashboard.frontend.refund_dialog import RefundDialog
from finance_dashboard.frontend.repayment_dialog import RepaymentDialog
from finance_dashboard.frontend.settlement_dialog import SettlementDialog
from finance_dashboard.frontend.share_dialog import ShareDialog
from finance_dashboard.frontend.transaction_table import TransactionTable

# As a paragraph, because Qt does not wrap tooltips without markup.
TRANSFER_HINT = (
    "<p>Eine Umbuchung ist eine Überweisung zwischen deinen eigenen Konten, auch bei "
    "verschiedenen Banken. Sie zählt weder als Einnahme noch als Ausgabe.</p>"
)


class TransactionActions(Button):
    """Button with the actions for the transactions selected in the table.

    The rows of the table need only an id and an entry, so the button also works
    for the transactions of an analysis.
    """

    data_changed = Signal()

    def __init__(
        self,
        table: TransactionTable,
        ledger: LedgerService,
        categories: CategoryService,
        refunds: RefundService,
        deductions: DeductionService,
        sharing: SharingService,
    ) -> None:
        super().__init__("&Weitere Aktionen")
        self._table = table
        self._ledger = ledger
        self._categories = categories
        self._refunds = refunds
        self._deductions = deductions
        self._sharing = sharing
        self.setMenu(Menu(parent=self))
        self.menu().setToolTipsVisible(True)

        self.mark_action = self._add("Als &Umbuchung markieren", "link")
        self.unmark_action = self._add("&Keine Umbuchung", "close")
        self.mark_action.setToolTip(TRANSFER_HINT)
        self.unmark_action.setToolTip(TRANSFER_HINT)
        self.menu().addSeparator()
        self.link_refund_action = self._add("Als &Erstattung verknüpfen …", "link")
        self.unlink_refund_action = self._add("Erstattung &lösen", "close")
        self.link_deduction_action = self._add(
            "Als &Abzug von Einnahmen verknüpfen …", "link"
        )
        self.unlink_deduction_action = self._add("A&bzug lösen", "close")
        self.menu().addSeparator()
        self.share_action = self._add("Mit &Gruppe teilen …", "group")
        self.unshare_action = self._add("&Teilen aufheben", "close")
        self.repay_action = self._add("Als &Rückzahlung zuordnen …", "group")
        self.unrepay_action = self._add("Rückzahlung l&ösen", "close")
        self.menu().addSeparator()
        self.settle_action = self._add("&Verrechnungsdatum ändern …", "calendar")
        self.unsettle_action = self._add("Verrechnungsdatum &zurücksetzen", "close")

        self.mark_action.triggered.connect(lambda: self._set_transfer(True))
        self.unmark_action.triggered.connect(lambda: self._set_transfer(False))
        self.link_refund_action.triggered.connect(self._link_refund)
        self.unlink_refund_action.triggered.connect(self._unlink_refunds)
        self.link_deduction_action.triggered.connect(self._link_deduction)
        self.unlink_deduction_action.triggered.connect(self._unlink_deductions)
        self.share_action.triggered.connect(self._share)
        self.unshare_action.triggered.connect(self._unshare)
        self.repay_action.triggered.connect(self._repay)
        self.unrepay_action.triggered.connect(self._unrepay)
        self.settle_action.triggered.connect(self._settle)
        self.unsettle_action.triggered.connect(self._unsettle)
        table.selectionModel().selectionChanged.connect(self.update_actions)
        self.update_actions()

    def update_actions(self) -> None:
        rows = self._table.selected_rows()
        kinds = {row.entry.kind for row in rows}
        single = rows[0].entry if len(rows) == 1 else None
        # Incoming transfers too, so that the user learns why they cannot be linked.
        incoming = (EntryKind.INCOME, EntryKind.TRANSFER)
        is_incoming = single is not None and single.transaction.details.amount > 0
        self.mark_action.setEnabled(
            any(
                _can_be_transfer(row.entry) and row.entry.kind is not EntryKind.TRANSFER
                for row in rows
            )
        )
        self.unmark_action.setEnabled(EntryKind.TRANSFER in kinds)
        self.link_refund_action.setEnabled(
            is_incoming and single.kind in (*incoming, EntryKind.REFUND)
        )
        self.unlink_refund_action.setEnabled(EntryKind.REFUND in kinds)
        # Outgoing transfers too, for the same reason as above.
        outgoing = (EntryKind.EXPENSE, EntryKind.TRANSFER, EntryKind.DEDUCTION)
        self.link_deduction_action.setEnabled(
            single is not None
            and single.transaction.details.amount < 0
            and single.kind in outgoing
        )
        self.unlink_deduction_action.setEnabled(EntryKind.DEDUCTION in kinds)
        self.share_action.setEnabled(
            single is not None and single.kind is EntryKind.EXPENSE
        )
        self.unshare_action.setEnabled(any(row.entry.is_shared for row in rows))
        self.repay_action.setEnabled(
            is_incoming and single.kind in (*incoming, EntryKind.REPAYMENT)
        )
        self.unrepay_action.setEnabled(EntryKind.REPAYMENT in kinds)
        # A refund counts on the settlement date of its purchase.
        self.settle_action.setEnabled(bool(rows) and EntryKind.REFUND not in kinds)
        self.unsettle_action.setEnabled(
            any(row.entry.settlement_date is not None for row in rows)
        )
        # Not all actions of the menu, because Qt considers separators enabled.
        actions = [a for a in self.menu().actions() if not a.isSeparator()]
        self.setEnabled(any(action.isEnabled() for action in actions))

    def _add(self, text: str, icon: str) -> QAction:
        action = QAction(text, self.menu())
        set_icon(action, icon)
        self.menu().addAction(action)
        return action

    def _ids_of(self, kind: EntryKind) -> list[str]:
        return [row.id for row in self._table.selected_rows() if row.entry.kind is kind]

    def _load[T](self, load: Callable[[], T]) -> T | None:
        """Return the result of load, or None after showing its error."""
        try:
            return load()
        except (InvalidInputError, StorageError) as error:
            show_problem(self, str(error))
            return None

    def _set_transfer(self, is_transfer: bool) -> None:
        changed_ids = {
            row.id
            for row in self._table.selected_rows()
            if _can_be_transfer(row.entry)
            and (row.entry.kind is EntryKind.TRANSFER) != is_transfer
        }
        change = partial(self._ledger.set_transfer, changed_ids, is_transfer)
        if try_action(self, change):
            self.data_changed.emit()

    def _link_refund(self) -> None:
        (row,) = self._table.selected_rows()
        loaded = self._load(
            lambda: (
                self._refunds.candidates(row.id),
                self._categories.categories(),
                self._refunds.parts_of(row.id),
            )
        )
        if loaded is not None:
            self._open(RefundDialog(self._refunds, row.entry, *loaded, self.window()))

    def _unlink_refunds(self) -> None:
        self._for_each(self._ids_of(EntryKind.REFUND), self._refunds.unlink)

    def _link_deduction(self) -> None:
        (row,) = self._table.selected_rows()
        loaded = self._load(
            lambda: (
                self._deductions.candidates(row.id),
                self._categories.categories(),
                self._deductions.parts_of(row.id),
            )
        )
        if loaded is not None:
            self._open(
                DeductionDialog(self._deductions, row.entry, *loaded, self.window())
            )

    def _unlink_deductions(self) -> None:
        self._for_each(self._ids_of(EntryKind.DEDUCTION), self._deductions.unlink)

    def _share(self) -> None:
        (row,) = self._table.selected_rows()
        loaded = self._load(
            lambda: (self._sharing.groups(), self._sharing.shares_of(row.id))
        )
        if loaded is None:
            return
        groups, shares = loaded
        if not groups:
            show_problem(self, "Lege zuerst unter „Gruppen“ eine Gruppe an.")
            return
        dialog = ShareDialog(self._sharing, row.entry, groups, shares, self.window())
        self._open(dialog)

    def _unshare(self) -> None:
        ids = [row.id for row in self._table.selected_rows() if row.entry.is_shared]
        self._for_each(ids, self._sharing.unshare)

    def _repay(self) -> None:
        (row,) = self._table.selected_rows()
        loaded = self._load(
            lambda: (self._sharing.groups(), self._sharing.repayment_of(row.id))
        )
        if loaded is None:
            return
        groups, existing = loaded
        if not any(details.people for details in groups):
            show_problem(self, "Lege zuerst unter „Gruppen“ eine Person an.")
            return
        self._open(
            RepaymentDialog(self._sharing, row.entry, groups, existing, self.window())
        )

    def _unrepay(self) -> None:
        self._for_each(self._ids_of(EntryKind.REPAYMENT), self._sharing.unrepay)

    def _settle(self) -> None:
        entries = [row.entry for row in self._table.selected_rows()]
        self._open(SettlementDialog(self._ledger, entries, self.window()))

    def _unsettle(self) -> None:
        ids = [
            row.id
            for row in self._table.selected_rows()
            if row.entry.settlement_date is not None
        ]
        if try_action(self, partial(self._ledger.set_settlement_date, ids, None)):
            self.data_changed.emit()

    def _open(self, dialog: QDialog) -> None:
        run_dialog(dialog)
        # Also after canceling, because a failed save may have written a part.
        self.data_changed.emit()

    def _for_each(self, ids: list[str], action: Callable[[str], None]) -> None:
        for id_ in ids:
            if not try_action(self, partial(action, id_)):
                break
        # Also after an error, because a part may have been saved.
        self.data_changed.emit()


def _can_be_transfer(entry: LedgerEntry) -> bool:
    """Linked transactions are never transfers."""
    return not entry.is_linked
