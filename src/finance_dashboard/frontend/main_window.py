"""Main application window."""

from PySide6.QtWidgets import QLabel, QMainWindow, QTabWidget, QVBoxLayout, QWidget

from finance_dashboard.backend.application.ports import StorageError
from finance_dashboard.backend.application.services import Services
from finance_dashboard.frontend.accounts_view import AccountsView
from finance_dashboard.frontend.import_dialog import ImportDialog
from finance_dashboard.frontend.categories_view import CategoriesView
from finance_dashboard.frontend.dialogs import run_dialog, show_problem
from finance_dashboard.frontend.transactions_view import TransactionsView
from finance_dashboard.frontend.unassigned_view import UnassignedView


class MainWindow(QMainWindow):
    """Shows one tab per view.

    Views emit data_changed after a change. Each view is then refreshed as soon as it is
    visible, so hidden views do not load data.
    """

    def __init__(self, services: Services) -> None:
        super().__init__()
        self._services = services
        self.setWindowTitle("Finance Dashboard")
        self.resize(1200, 800)

        self.error_label = QLabel()
        self.error_label.setWordWrap(True)
        self.tabs = QTabWidget()
        self.transactions_view = TransactionsView(
            services.accounts,
            services.ledger,
            services.categories,
            services.categorization,
        )
        self.unassigned_view = UnassignedView(
            services.accounts,
            services.ledger,
            services.categories,
            services.categorization,
        )
        self.categories_view = CategoriesView(
            services.categories, services.categorization
        )
        self.accounts_view = AccountsView(services.accounts)
        self.tabs.addTab(self.transactions_view, "Umsätze")
        self.tabs.addTab(self.unassigned_view, "Nicht zugeordnet")
        self.tabs.addTab(self.categories_view, "Kategorien")
        self.tabs.addTab(self.accounts_view, "Konten")
        self._views = tuple(self.tabs.widget(i) for i in range(self.tabs.count()))
        self._outdated_views = set(self._views)

        content = QWidget()
        layout = QVBoxLayout(content)
        layout.addWidget(self.error_label)
        layout.addWidget(self.tabs)
        self.setCentralWidget(content)

        for view in self._views:
            view.data_changed.connect(self._refresh_all)
        self.transactions_view.import_requested.connect(self._import)
        self.tabs.currentChanged.connect(self._refresh_visible)
        self._refresh_visible()

    def _refresh_all(self) -> None:
        self._outdated_views = set(self._views)
        self._refresh_visible()

    def _refresh_visible(self) -> None:
        view = self.tabs.currentWidget()
        problems: list[str] = []
        if view in self._outdated_views:
            for load in (self._services.categories.create_defaults, view.refresh):
                try:
                    load()
                except StorageError as error:
                    problems.append(str(error))
            if not problems:
                self._outdated_views.discard(view)
        lines = ["Daten können nicht geladen werden:", *dict.fromkeys(problems)]
        self.error_label.setText("\n".join(lines))
        self.error_label.setVisible(bool(problems))

    def _import(self) -> None:
        try:
            accounts = self._services.accounts.accounts()
        except StorageError as error:
            show_problem(self, str(error))
            return
        if not accounts:
            self.tabs.setCurrentWidget(self.accounts_view)
            show_problem(self, "Bitte legen Sie zuerst ein Konto an.")
            return
        run_dialog(ImportDialog(self._services.imports, accounts, self))
        # Also after canceling, because a failed import may have saved a part.
        self._refresh_all()
