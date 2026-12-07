"""View of all transactions without a category (TRA-3)."""

from finance_dashboard.backend.application.account_service import AccountService
from finance_dashboard.backend.application.categorization_service import (
    CategorizationService,
)
from finance_dashboard.backend.application.category_service import CategoryService
from finance_dashboard.backend.application.ledger_service import LedgerService
from finance_dashboard.frontend.design.display import Card, EmptyState, label
from finance_dashboard.frontend.presenters.categories import UNASSIGNED_NAME
from finance_dashboard.frontend.presenters.formatting import format_transaction_count
from finance_dashboard.frontend.presenters.transactions import create_rows
from finance_dashboard.frontend.transaction_table import TransactionTable
from finance_dashboard.frontend.view import View


class UnassignedView(View):
    def __init__(
        self,
        accounts: AccountService,
        ledger: LedgerService,
        categories: CategoryService,
        categorization: CategorizationService,
    ) -> None:
        super().__init__(UNASSIGNED_NAME)
        self.table = TransactionTable(categorization)
        self.set_main_action(self.table.category_button)
        self._accounts = accounts
        self._ledger = ledger
        self._categories = categories

        self.count_label = label("", "muted")
        self.content_card = Card()
        self.content_card.add(self.count_label)
        self.content_card.add(self.table)
        self.empty_card = Card()
        self.empty_card.add(
            EmptyState(
                "success",
                "Nichts zu tun",
                "Alle importierten Umsätze haben eine Kategorie.",
            )
        )
        self.body.addWidget(self.content_card)
        self.body.addWidget(self.empty_card)
        self.empty_card.hide()
        self.table.data_changed.connect(self.data_changed)

    def refresh(self) -> None:
        entries = [entry for entry in self._ledger.entries() if entry.is_unassigned]
        categories = self._categories.categories()
        rows = create_rows(entries, self._accounts.accounts(), categories)
        self.table.show_transactions(rows, categories)
        self.count_label.setText(
            f"{format_transaction_count(len(rows))}. "
            "Halte Strg oder Umschalt, um mehrere auszuwählen."
        )
        self.content_card.setVisible(bool(rows))
        self.table.category_button.setVisible(bool(rows))
        self.empty_card.setVisible(not rows)
