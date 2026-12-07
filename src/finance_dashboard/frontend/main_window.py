"""Main application window."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QMainWindow,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from finance_dashboard.backend.application.ports import StorageError
from finance_dashboard.backend.application.services import Services
from finance_dashboard.frontend.accounts_view import AccountsView
from finance_dashboard.frontend.analysis_view import AnalysisView
from finance_dashboard.frontend.categories_view import CategoriesView
from finance_dashboard.frontend.design.controls import Button
from finance_dashboard.frontend.design.display import Level
from finance_dashboard.frontend.design.navigation import Sidebar
from finance_dashboard.frontend.design.tokens import Space
from finance_dashboard.frontend.envelopes_view import EnvelopesView
from finance_dashboard.frontend.groups_view import GroupsView
from finance_dashboard.frontend.dialogs import run_dialog, show_problem
from finance_dashboard.frontend.import_dialog import ImportDialog
from finance_dashboard.frontend.message_area import MessageArea
from finance_dashboard.frontend.transactions_view import TransactionsView
from finance_dashboard.frontend.unassigned_view import UnassignedView
from finance_dashboard.frontend.view import View


class MainWindow(QMainWindow):
    """Shows one view at a time, chosen in the sidebar.

    Views emit data_changed after a change. Each view is then refreshed as soon as it is
    visible, so hidden views do not load data.
    """

    def __init__(self, services: Services) -> None:
        super().__init__()
        self._services = services
        self.setWindowTitle("FinanceDashboard")
        self.resize(1280, 800)

        self.transactions_view = TransactionsView(
            services.accounts,
            services.ledger,
            services.categories,
            services.categorization,
            services.refunds,
            services.deductions,
            services.sharing,
        )
        self.unassigned_view = UnassignedView(
            services.accounts,
            services.ledger,
            services.categories,
            services.categorization,
        )
        self.analysis_view = AnalysisView(
            services.accounts,
            services.analysis,
            services.categories,
            services.categorization,
            services.ledger,
            services.refunds,
            services.deductions,
            services.sharing,
        )
        self.categories_view = CategoriesView(
            services.categories, services.categorization, services.envelopes
        )
        self.envelopes_view = EnvelopesView(
            services.accounts,
            services.analysis,
            services.envelopes,
            services.categories,
        )
        self.groups_view = GroupsView(
            services.accounts,
            services.ledger,
            services.categories,
            services.categorization,
            services.refunds,
            services.deductions,
            services.sharing,
        )
        self.accounts_view = AccountsView(services.accounts)
        entries: list[tuple[str, str, View]] = [
            ("list", "Umsätze", self.transactions_view),
            ("inbox", "Nicht zugeordnet", self.unassigned_view),
            ("overview", "Auswertung", self.analysis_view),
            ("envelope", "Umschläge", self.envelopes_view),
            ("group", "Gruppen", self.groups_view),
            ("tag", "Kategorien", self.categories_view),
            ("account", "Konten", self.accounts_view),
        ]
        self._views = [view for _, _, view in entries]
        self._outdated_views = set(self._views)
        self.sidebar = Sidebar([(icon, title) for icon, title, _ in entries])
        self.pages = QStackedWidget()
        for view in self._views:
            self.pages.addWidget(_scrollable(view))
            view.data_changed.connect(self._refresh_all)
        self.message_area = MessageArea()
        # In line with the cards of the views.
        self.message_area.setContentsMargins(Space.S, Space.S, Space.L, 0)
        self.setCentralWidget(self._create_content())

        self.transactions_view.import_requested.connect(self._import)
        self.sidebar.currentRowChanged.connect(self._show_page)
        self._refresh_visible()

    def show_view(self, view: View) -> None:
        self.sidebar.setCurrentRow(self._views.index(view))

    def current_view(self) -> View:
        return self._views[self.pages.currentIndex()]

    def _create_content(self) -> QWidget:
        main = QVBoxLayout()
        main.setSpacing(Space.S)
        main.addWidget(self.message_area)
        main.addWidget(self.pages, 1)
        content = QWidget()
        layout = QHBoxLayout(content)
        layout.setContentsMargins(Space.L, Space.L, Space.S, Space.S)
        layout.setSpacing(Space.L)
        layout.addWidget(self.sidebar)
        layout.addLayout(main, 1)
        return content

    def _show_page(self, position: int) -> None:
        self.pages.setCurrentIndex(position)
        self._refresh_visible()

    def _refresh_all(self) -> None:
        self._outdated_views = set(self._views)
        self._refresh_visible()

    def _refresh_visible(self) -> None:
        view = self.current_view()
        problems: list[str] = []
        if view in self._outdated_views:
            for load in (self._services.categories.prepare, view.refresh):
                try:
                    load()
                except StorageError as error:
                    problems.append(str(error))
            if not problems:
                self._outdated_views.discard(view)
        if problems:
            self._show_load_problems(problems)
        else:
            self.message_area.clear()

    def _show_load_problems(self, problems: list[str]) -> None:
        retry_button = Button("Erneut laden")
        retry_button.clicked.connect(self._refresh_all)
        advice = (
            "Die Datei wurde nicht verändert. Korrigiere sie oder ersetze sie durch eine "
            "Sicherung."
        )
        self.message_area.show_message(
            Level.ERROR,
            "Daten können nicht geladen werden",
            "\n".join([*dict.fromkeys(problems), advice]),
            retry_button,
        )

    def _import(self) -> None:
        try:
            accounts = self._services.accounts.accounts()
        except StorageError as error:
            show_problem(self, str(error))
            return
        if not accounts:
            self.show_view(self.accounts_view)
            show_problem(self, "Lege zuerst ein Konto an.")
            return
        run_dialog(ImportDialog(self._services.imports, accounts, self))
        # Also after canceling, because a failed import may have saved a part.
        self._refresh_all()


def _scrollable(view: View) -> QScrollArea:
    """Let a view scroll if its content is higher than the window.

    The view gets the role of a page, so that it shows the window background.
    """
    area = QScrollArea()
    area.setWidget(view)
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.Shape.NoFrame)
    area.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    view.setProperty("role", "page")
    return area
