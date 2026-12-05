"""Selection of one, several or all accounts."""

from collections.abc import Iterable

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QCheckBox, QVBoxLayout, QWidget, QWidgetAction

from finance_dashboard.backend.domain.accounts import Account
from finance_dashboard.frontend.design.controls import Button, Menu
from finance_dashboard.frontend.design.tokens import Space


class AccountFilter(Button):
    """Button with a menu of check boxes. No checked account means all accounts."""

    selection_changed = Signal()

    def __init__(self) -> None:
        super().__init__("")
        self.setAccessibleName("Konten")
        self._accounts: list[Account] = []
        self._selected_ids: set[str] = set()
        self._boxes: dict[str, QCheckBox] = {}
        self.setMenu(Menu(parent=self))
        self._update_button()

    def selected_ids(self) -> set[str] | None:
        """Return the selected accounts, or None for all accounts."""
        return set(self._selected_ids) or None

    def set_accounts(self, accounts: Iterable[Account]) -> None:
        """Offer these accounts and keep the selection of those that still exist."""
        accounts = list(accounts)
        # The menu must not be rebuilt while the user selects accounts in it.
        if accounts == self._accounts:
            return
        self._accounts = accounts
        self._selected_ids &= {account.id for account in accounts}
        self.menu().clear()
        self._boxes.clear()
        for account in accounts:
            self._add_check_box(account)
        self._update_button()

    def set_selected_ids(self, account_ids: Iterable[str] | None) -> None:
        """Select these accounts, or all for None, without emitting selection_changed."""
        self._selected_ids = set(account_ids or ()) & self._boxes.keys()
        for account_id, box in self._boxes.items():
            box.blockSignals(True)
            box.setChecked(account_id in self._selected_ids)
            box.blockSignals(False)
        self._update_button()

    def _add_check_box(self, account: Account) -> None:
        # Unlike a normal menu entry, a check box keeps the menu open.
        box = QCheckBox(_escape(account.name))
        box.setChecked(account.id in self._selected_ids)
        box.toggled.connect(lambda checked: self._select(account.id, checked))
        self._boxes[account.id] = box
        entry = QWidget()
        layout = QVBoxLayout(entry)
        layout.setContentsMargins(Space.S, Space.XS, Space.L, Space.XS)
        layout.addWidget(box)
        action = QWidgetAction(self.menu())
        action.setDefaultWidget(entry)
        self.menu().addAction(action)

    def _select(self, account_id: str, is_selected: bool) -> None:
        if is_selected:
            self._selected_ids.add(account_id)
        else:
            self._selected_ids.discard(account_id)
        self._update_button()
        self.selection_changed.emit()

    def _update_button(self) -> None:
        names = [a.name for a in self._accounts if a.id in self._selected_ids]
        self.setText(_escape(", ".join(names) or "Alle Konten"))
        self.setEnabled(bool(self._accounts))


def _escape(text: str) -> str:
    """Keep Qt from using & as the mark of a keyboard shortcut."""
    return text.replace("&", "&&")
