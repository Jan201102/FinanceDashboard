"""Main application window."""

from PySide6.QtWidgets import QLabel, QMainWindow, QTabWidget, QVBoxLayout, QWidget

from finance_dashboard.backend.application.errors import InvalidInputError
from finance_dashboard.backend.application.ports import StorageError
from finance_dashboard.backend.application.services import Services
from finance_dashboard.frontend.accounts_view import AccountsView
from finance_dashboard.frontend.import_dialog import ImportDialog
from finance_dashboard.frontend.dialogs import run_dialog, try_action
from finance_dashboard.frontend.transactions_view import TransactionsView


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
        self.transactions_view = TransactionsView(services.accounts, services.ledger)
        self.accounts_view = AccountsView(services.accounts)
        self.tabs.addTab(self.transactions_view, "Umsätze")
        self.tabs.addTab(self.accounts_view, "Konten")
        self._views = (self.transactions_view, self.accounts_view)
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
        error_text = ""
        if view in self._outdated_views:
            try:
                view.refresh()
                self._outdated_views.discard(view)
            except StorageError as error:
                error_text = f"Die Daten können nicht geladen werden. {error}"
        self.error_label.setText(error_text)
        self.error_label.setVisible(bool(error_text))

    def _import(self) -> None:
        try_action(self, self._open_import_dialog)

    def _open_import_dialog(self) -> None:
        accounts = self._services.accounts.accounts()
        if not accounts:
            self.tabs.setCurrentWidget(self.accounts_view)
            raise InvalidInputError("Bitte legen Sie zuerst ein Konto an.")
        run_dialog(ImportDialog(self._services.imports, accounts, self))
        # Also after canceling, because a failed import may have saved a part.
        self._refresh_all()
