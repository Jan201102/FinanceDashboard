"""Envelope budgets per month (ENV)."""

from datetime import date
from functools import partial

from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QSizePolicy, QWidget

from finance_dashboard.backend.application.account_service import AccountService
from finance_dashboard.backend.application.analysis_service import AnalysisService
from finance_dashboard.backend.application.category_service import CategoryService
from finance_dashboard.backend.application.envelope_service import (
    EnvelopeDetails,
    EnvelopeService,
)
from finance_dashboard.backend.application.ports import StorageError
from finance_dashboard.backend.domain.analysis import Period
from finance_dashboard.backend.domain.envelopes import EnvelopeStatus
from finance_dashboard.frontend.account_filter import AccountFilter
from finance_dashboard.frontend.design.controls import Button, IconButton, Variant
from finance_dashboard.frontend.design.display import (
    Card,
    EmptyState,
    EnvelopeCard,
    StatTile,
    amount_label,
    label,
)
from finance_dashboard.frontend.design.navigation import PeriodSwitcher
from finance_dashboard.frontend.design.tokens import Space
from finance_dashboard.frontend.dialogs import (
    confirm_delete,
    run_dialog,
    show_problem,
    try_action,
)
from finance_dashboard.frontend.envelope_dialog import EnvelopeDialog, Save
from finance_dashboard.frontend.presenters.analysis import period_name
from finance_dashboard.frontend.presenters.envelopes import (
    category_options,
    month_totals,
)
from finance_dashboard.frontend.view import View, row

COLUMNS = 3


class EnvelopesView(View):
    def __init__(
        self,
        accounts: AccountService,
        analysis: AnalysisService,
        envelopes: EnvelopeService,
        categories: CategoryService,
    ) -> None:
        super().__init__("Umschläge")
        self._accounts = accounts
        self._analysis = analysis
        self._envelopes = envelopes
        self._categories = categories
        self._period: Period | None = None
        self._latest: date | None = None
        self._details: dict[str, EnvelopeDetails] = {}

        self.period_switcher = PeriodSwitcher("")
        self.create_button = Button("Umschlag &anlegen", Variant.PRIMARY, "plus")
        header = QWidget()
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(Space.M)
        header_layout.addWidget(self.period_switcher)
        header_layout.addWidget(self.create_button)
        self.set_main_action(header)

        self.account_filter = AccountFilter()
        accounts_card = Card()
        accounts_card.add(
            row(label("Zählen für die Umschläge:", "muted"), self.account_filter)
        )
        # As high as the highest tile, which also gives all tiles the same height.
        summary_widget = QWidget()
        summary_widget.setSizePolicy(
            QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum
        )
        self.summary = QHBoxLayout(summary_widget)
        self.summary.setContentsMargins(0, 0, 0, 0)
        self.summary.setSpacing(Space.L)
        self.grid_widget = QWidget()
        self.grid = QGridLayout(self.grid_widget)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(Space.L)
        self.empty_card = self._create_empty_card()
        self.body.addWidget(accounts_card)
        self.body.addWidget(summary_widget)
        self.body.addWidget(self.grid_widget)
        self.body.addWidget(self.empty_card)
        self.body.addStretch()

        self.create_button.clicked.connect(self._create)
        self.period_switcher.moved.connect(self._move)
        self.account_filter.selection_changed.connect(self._choose_accounts)

    @property
    def period(self) -> Period | None:
        return self._period

    def refresh(self) -> None:
        self.account_filter.set_accounts(self._accounts.accounts())
        self.account_filter.set_selected_ids(self._envelopes.account_ids())
        latest = self._analysis.latest_booking_date()
        # Start at the newest data, also when it arrives after the first visit.
        if self._period is None or (self._latest is None and latest is not None):
            self._period = Period.containing(latest or date.today(), whole_year=False)
        self._latest = latest
        self._show_month()

    def _create_empty_card(self) -> Card:
        button = Button("Umschlag anlegen", Variant.PRIMARY, "plus")
        button.clicked.connect(self._create)
        card = Card()
        card.add(
            EmptyState(
                "envelope",
                "Noch keine Umschläge",
                "Lege einen Umschlag mit einem monatlichen Budget an und wähle die "
                "Kategorien, die dazugehören.",
                button,
            )
        )
        card.hide()
        return card

    def _show_month(self) -> None:
        self.period_switcher.set_text(period_name(self._period))
        # Loaded together, so that the cards and their buttons always agree.
        self._details = {d.envelope.id: d for d in self._envelopes.envelopes()}
        statuses = self._envelopes.month(self._period.year, self._period.month)
        self._show_summary(statuses)
        self._show_cards(statuses)
        has_envelopes = bool(statuses)
        self.grid_widget.setVisible(has_envelopes)
        self.create_button.setVisible(has_envelopes)
        self.empty_card.setVisible(not has_envelopes)

    def _show_summary(self, statuses: list[EnvelopeStatus]) -> None:
        _clear(self.summary)
        if not statuses:
            return
        totals = month_totals(statuses)
        tiles = [
            StatTile("Budget", amount_label(totals.budget, "display")),
            StatTile("Ausgegeben", amount_label(totals.spent, "display")),
            StatTile("Übrig", amount_label(totals.left, "display")),
        ]
        if totals.overspent:
            overspent = amount_label(totals.overspent, "display")
            overspent.setProperty("tone", "danger")
            tiles.append(StatTile("Überzogen", overspent, "Zählt nicht gegen „Übrig“."))
        for tile in tiles:
            self.summary.addWidget(tile, 1)

    def _show_cards(self, statuses: list[EnvelopeStatus]) -> None:
        _clear(self.grid)
        for position, status in enumerate(statuses):
            card = EnvelopeCard(
                status.envelope.name, status.spent, status.envelope.budget
            )
            if not self._details[status.envelope.id].category_ids:
                card.add(
                    label(
                        "Keine Kategorien mehr. Bearbeite den Umschlag.",
                        "caption",
                        wrap=True,
                    )
                )
            card.add(self._card_actions(status.envelope.id, status.envelope.name))
            self.grid.addWidget(card, *divmod(position, COLUMNS))
        for column in range(COLUMNS):
            self.grid.setColumnStretch(column, 1)

    def _card_actions(self, envelope_id: str, name: str) -> QHBoxLayout:
        edit = IconButton("edit", f"Umschlag „{name}“ bearbeiten")
        delete = IconButton("trash", f"Umschlag „{name}“ löschen")
        edit.clicked.connect(partial(self._edit, envelope_id))
        delete.clicked.connect(partial(self._delete, envelope_id))
        actions = QHBoxLayout()
        actions.addStretch()
        actions.addWidget(edit)
        actions.addWidget(delete)
        return actions

    def _move(self, step: int) -> None:
        if self._period is None:
            return
        self._period = self._period.next() if step > 0 else self._period.previous()
        try_action(self, self._show_month)

    def _choose_accounts(self) -> None:
        account_ids = self.account_filter.selected_ids()
        try_action(self, partial(self._envelopes.choose_accounts, account_ids))
        # Only the envelopes depend on it, so other views need not be reloaded.
        try_action(self, self.refresh)

    def _create(self) -> None:
        # One ID for the whole dialog, so that a retry completes an interrupted save.
        create = partial(self._envelopes.create, self._envelopes.new_id())
        self._open_dialog(None, create)

    def _edit(self, envelope_id: str) -> None:
        details = self._details[envelope_id]
        self._open_dialog(details, partial(self._envelopes.update, envelope_id))

    def _open_dialog(self, details: EnvelopeDetails | None, save: Save) -> None:
        edited_id = details.envelope.id if details else None
        try:
            categories = self._categories.categories()
        except StorageError as error:
            show_problem(self, str(error))
            return
        options = category_options(categories, self._details.values(), edited_id)
        run_dialog(EnvelopeDialog(save, details, options, self))
        # Also after canceling, because a failed save may have written a part.
        self.data_changed.emit()

    def _delete(self, envelope_id: str) -> None:
        name = self._details[envelope_id].envelope.name
        if confirm_delete(
            self,
            f"Umschlag „{name}“ löschen?",
            "Die Kategorien und Umsätze bleiben erhalten.",
        ):
            try_action(self, partial(self._envelopes.delete, envelope_id))
            self.data_changed.emit()


def _clear(layout: QHBoxLayout | QGridLayout) -> None:
    while layout.count():
        widget = layout.takeAt(0).widget()
        if widget is not None:
            widget.deleteLater()
