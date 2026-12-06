"""Own spending per category and own income in a month or a year (ANA-1 to ANA-7),
down to the transactions that make up the spending of a category."""

from datetime import date

from PySide6.QtCore import QItemSelectionModel, QModelIndex
from PySide6.QtWidgets import QHBoxLayout, QSizePolicy, QStackedWidget, QWidget

from finance_dashboard.backend.application.account_service import AccountService
from finance_dashboard.backend.application.analysis_service import AnalysisService
from finance_dashboard.backend.application.categorization_service import (
    CategorizationService,
)
from finance_dashboard.backend.application.category_service import CategoryService
from finance_dashboard.backend.domain.analysis import MainSpending, Period
from finance_dashboard.backend.domain.categories import Category
from finance_dashboard.backend.domain.ledger import EntryKind
from finance_dashboard.frontend.account_filter import AccountFilter
from finance_dashboard.frontend.charts import available_charts
from finance_dashboard.frontend.design.controls import SegmentedControl
from finance_dashboard.frontend.design.display import Card, EmptyState, label
from finance_dashboard.frontend.design.formatting import format_amount
from finance_dashboard.frontend.design.navigation import PeriodSwitcher
from finance_dashboard.frontend.design.tokens import Space
from finance_dashboard.frontend.dialogs import try_action
from finance_dashboard.frontend.presenters.analysis import (
    CONTRIBUTION_COLUMNS,
    PART_COLUMNS,
    SHARE_COLUMNS,
    PartRow,
    SpendingOverview,
    contribution_rows,
    contribution_title,
    create_overview,
    part_rows,
    period_name,
)
from finance_dashboard.frontend.presenters.categories import UNASSIGNED_NAME
from finance_dashboard.frontend.table import RowTable
from finance_dashboard.frontend.transaction_table import TransactionTable
from finance_dashboard.frontend.view import View, row

YEAR = 1  # position in the segmented control, after Monat
CHART_HEIGHT = 320
# Longer lists of transactions scroll inside their card.
MAX_TRANSACTION_ROWS = 12
# None already means unassigned.
NO_SELECTION = object()


class AnalysisView(View):
    def __init__(
        self,
        accounts: AccountService,
        analysis: AnalysisService,
        categories: CategoryService,
        categorization: CategorizationService,
    ) -> None:
        super().__init__("Auswertung")
        self._accounts = accounts
        self._analysis = analysis
        self._categories = categories
        self._period: Period | None = None
        self._latest: date | None = None
        self._spending: list[MainSpending] = []
        # Unchanged while moving between periods, so the details stay open.
        self._selected: str | None | object = NO_SELECTION
        # The part of the selected main category whose transactions are shown.
        self._selected_part: str | None = None
        self._month = 1
        self._charts = available_charts()

        self.unit_control = SegmentedControl(["Monat", "Jahr"])
        self.period_switcher = PeriodSwitcher("")
        self.chart_control = SegmentedControl([c.name for c in self._charts])
        self.chart_control.setVisible(len(self._charts) > 1)
        self.set_main_action(self._create_period_controls())

        self.account_filter = AccountFilter()
        self.chart_area = QStackedWidget()
        self.not_drawn_label = label(
            "Nicht im Diagramm, weil die Erstattungen mindestens so hoch sind wie die "
            "Ausgaben:",
            "muted",
            wrap=True,
        )
        self.not_drawn_table = RowTable(SHARE_COLUMNS)
        self.summary_label = label("", "muted")
        self.chart_card = self._create_chart_card()
        self.detail_title = label("", "heading")
        # With row_id, the selected part stays highlighted when the rows are reloaded.
        self.detail_table = RowTable(PART_COLUMNS, row_id=lambda part: part.category_id)
        self.detail_hint = label(
            "Ordne diese Umsätze unter „Nicht zugeordnet“ einer Kategorie zu.", "muted"
        )
        self.detail_card = Card()
        self.detail_card.add(self.detail_title)
        self.detail_card.add(self.detail_table)
        self.detail_card.add(self.detail_hint)
        self.detail_card.hide()
        self.transactions_title = label("", "heading")
        self.transactions_table = TransactionTable(categorization, CONTRIBUTION_COLUMNS)
        self.refund_hint = label(
            "Erstattungen zählen in der Kategorie ihres Kaufs. Ändere die Kategorie "
            "beim Kauf, um sie zu verschieben.",
            "muted",
            wrap=True,
        )
        self.transactions_card = self._create_transactions_card()
        self.body.addWidget(self.chart_card)
        self.body.addWidget(self.detail_card)
        self.body.addWidget(self.transactions_card)
        self.body.addStretch()

        self.unit_control.changed.connect(self._change_unit)
        self.period_switcher.moved.connect(self._move)
        self.chart_control.changed.connect(lambda _: self._show_safely())
        self.account_filter.selection_changed.connect(self._show_safely)
        self.not_drawn_table.activated.connect(self._select_not_drawn)
        self.not_drawn_table.clicked.connect(self._select_not_drawn)
        # Activation also comes with a double click, after its first click. So only
        # the click toggles, and activation only opens.
        self.detail_table.clicked.connect(self._toggle_part)
        self.detail_table.activated.connect(self._open_part)
        self.transactions_table.data_changed.connect(self.data_changed)

    @property
    def period(self) -> Period | None:
        return self._period

    def refresh(self) -> None:
        self.account_filter.set_accounts(self._accounts.accounts())
        latest = self._analysis.latest_booking_date()
        # Start at the newest data, also when it arrives after the first visit.
        if self._period is None or (self._latest is None and latest is not None):
            self._period = Period.containing(latest or date.today(), whole_year=False)
        self._latest = latest
        self._show()

    def select(self, key: str | None, part_id: str | None = None) -> None:
        """Show the parts of a main category, or None for unassigned. With part_id,
        also show the transactions of that part."""
        if key != self._selected:
            self._selected_part = None
            # Otherwise, the table keeps a row of the old category selected.
            self.detail_table.clearSelection()
        if part_id is not None:
            self._selected_part = part_id
        self._selected = key
        # The transactions of a part are read from the files, which can fail.
        try_action(self, self._show_detail)
        if part_id is not None:
            self._select_part_row(part_id)

    def select_part(self, category_id: str | None) -> None:
        """Show the transactions of a part of the selected main category, or hide
        them for None."""
        self._selected_part = category_id
        if category_id is None:
            self.detail_table.clearSelection()
        try_action(self, self._show_transactions)

    def _select_part_row(self, part_id: str) -> None:
        """Select only this row. selectRow would add to the old selection while
        Ctrl is held."""
        ids = [part.category_id for part in self.detail_table.rows()]
        if part_id in ids:
            index = self.detail_table.model().index(ids.index(part_id), 0)
            flags = QItemSelectionModel.SelectionFlag
            self.detail_table.selectionModel().setCurrentIndex(
                index, flags.ClearAndSelect | flags.Rows
            )

    def _toggle_part(self, index: QModelIndex) -> None:
        category_id = self.detail_table.rows()[index.row()].category_id
        is_shown = self._selected_part == category_id
        self.select_part(None if is_shown else category_id)

    def _open_part(self, index: QModelIndex) -> None:
        self.select_part(self.detail_table.rows()[index.row()].category_id)

    def _select_not_drawn(self) -> None:
        for share in self.not_drawn_table.selected_rows():
            self.select(share.key)

    def _create_period_controls(self) -> QWidget:
        controls = QWidget()
        layout = QHBoxLayout(controls)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(Space.M)
        layout.addWidget(self.chart_control)
        layout.addWidget(self.unit_control)
        layout.addWidget(self.period_switcher)
        return controls

    def _create_chart_card(self) -> Card:
        card = Card("Ausgaben nach Kategorie")
        card.add(row(self.account_filter, self.summary_label))
        self.chart_area.setMinimumHeight(CHART_HEIGHT)
        # Not stretched by spare height, so the chart keeps its size when the cards
        # below open or close.
        self.chart_area.setSizePolicy(
            QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed
        )
        card.add(self.chart_area)
        card.add(self.not_drawn_label)
        card.add(self.not_drawn_table)
        return card

    def _create_transactions_card(self) -> Card:
        card = Card()
        card.add(self.transactions_title)
        card.add(row(self.transactions_table.category_button))
        card.add(self.transactions_table)
        card.add(self.refund_hint)
        card.hide()
        return card

    def _change_unit(self, unit: int) -> None:
        if self._period is not None:
            # Back to the month that was shown before switching to the year.
            day = date(self._period.year, self._period.month or self._month, 1)
            self._period = Period.containing(day, whole_year=unit == YEAR)
            self._show_safely()

    def _move(self, step: int) -> None:
        if self._period is not None:
            self._period = self._period.next() if step > 0 else self._period.previous()
            self._show_safely()

    def _show_safely(self) -> None:
        try_action(self, self._show)

    def _show(self) -> None:
        if self._period is None:
            return
        self.period_switcher.set_text(period_name(self._period))
        if self._period.month is not None:
            self._month = self._period.month
        account_ids = self.account_filter.selected_ids()
        self._spending = self._analysis.spending(self._period, account_ids)
        overview = create_overview(self._spending)
        income = self._analysis.income(self._period, account_ids)
        self.summary_label.setText(
            f"Ausgaben: {format_amount(overview.total)}   "
            f"Einnahmen: {format_amount(income, show_plus=True)}"
        )
        self._show_chart(overview)
        self._show_not_drawn(overview)
        self._show_detail()

    def _show_chart(self, overview: SpendingOverview) -> None:
        while self.chart_area.count():
            old = self.chart_area.widget(0)
            self.chart_area.removeWidget(old)
            old.deleteLater()
        if overview.shares:
            chart = self._charts[max(self.chart_control.selected(), 0)]
            self.chart_area.addWidget(chart.create(overview.shares, self.select))
        elif overview.not_drawn:
            self.chart_area.addWidget(
                EmptyState(
                    "overview",
                    "Nichts zu zeichnen",
                    "In allen Kategorien überwiegen die Erstattungen.",
                )
            )
        else:
            self.chart_area.addWidget(
                EmptyState(
                    "overview",
                    f"Keine Ausgaben im Zeitraum {period_name(self._period)}",
                    "Wähle einen anderen Zeitraum oder andere Konten.",
                )
            )

    def _show_not_drawn(self, overview: SpendingOverview) -> None:
        has_hidden = bool(overview.not_drawn)
        self.not_drawn_table.set_rows(overview.not_drawn)
        self.not_drawn_table.fit_to_rows()
        self.not_drawn_label.setVisible(has_hidden)
        self.not_drawn_table.setVisible(has_hidden)

    def _show_detail(self) -> None:
        spending = next((s for s in self._spending if _key(s) == self._selected), None)
        if spending is None:
            self.detail_card.hide()
            self.transactions_card.hide()
            return
        name = spending.main.name if spending.main else UNASSIGNED_NAME
        self.detail_title.setText(f"{name} im Zeitraum {period_name(self._period)}")
        self.detail_table.set_rows(part_rows(spending))
        self.detail_table.fit_to_rows()
        self.detail_table.setVisible(spending.main is not None)
        self.detail_hint.setVisible(spending.main is None)
        self.detail_card.show()
        self._show_transactions()

    def _show_transactions(self) -> None:
        selected = self._selected_part_row()
        if selected is None or self._period is None:
            self.transactions_card.hide()
            return
        main, part = selected
        contributions = self._analysis.contributions(
            self._period, part.category_id, self.account_filter.selected_ids()
        )
        # The spending without subcategory is that of the main category itself.
        name = main.name if part.category_id == main.id else part.name
        self.transactions_title.setText(
            contribution_title(name, self._period, part.amount)
        )
        self.transactions_table.show_transactions(
            contribution_rows(contributions), self._categories.categories()
        )
        self.transactions_table.fit_to_rows(MAX_TRANSACTION_ROWS)
        self.refund_hint.setVisible(
            any(c.entry.kind is EntryKind.REFUND for c in contributions)
        )
        self.transactions_card.show()

    def _selected_part_row(self) -> tuple[Category, PartRow] | None:
        """Return the selected main category and part if it still has spending."""
        spending = next((s for s in self._spending if _key(s) == self._selected), None)
        if spending is None or spending.main is None:
            return None
        part = next(
            (p for p in part_rows(spending) if p.category_id == self._selected_part),
            None,
        )
        return None if part is None else (spending.main, part)


def _key(spending: MainSpending) -> str | None:
    return spending.main.id if spending.main else None
