"""Pages that combine the components as the real app could."""

from datetime import date
from decimal import Decimal

from PySide6.QtWidgets import (
    QAbstractItemView,
    QHeaderView,
    QListWidget,
    QScrollArea,
    QTableView,
    QTreeWidget,
    QTreeWidgetItem,
    QWidget,
)

from finance_dashboard.frontend.design.charts import CategoryChart
from finance_dashboard.frontend.design.controls import Button, Variant
from finance_dashboard.frontend.design.display import (
    EmptyState,
    EnvelopeCard,
    StatTile,
    amount_label,
    label,
)
from finance_dashboard.frontend.design.formatting import format_amount, format_month
from finance_dashboard.frontend.design.navigation import PeriodSwitcher
from finance_dashboard.frontend.design.tables import AMOUNT_ALIGNMENT, DataTable
from finance_dashboard.frontend.gallery.layout import card, columns, page
from finance_dashboard.frontend.gallery.samples import (
    ENVELOPES,
    SHARES,
    TransactionModel,
)


def overview_page() -> QScrollArea:
    return page(
        "Übersicht",
        columns(
            StatTile(
                "Kontostand",
                amount_label(Decimal("3812.46"), "display"),
                "Stand 27.03.2026",
            ),
            StatTile(
                "Einnahmen",
                amount_label(Decimal("2450.00"), "display", income=True),
                "wie im Februar",
            ),
            StatTile(
                "Eigene Ausgaben",
                amount_label(Decimal("1173.74"), "display"),
                f"{format_amount(Decimal('86.20'))} weniger als im Februar",
            ),
        ),
        card("Ausgaben nach Kategorie", CategoryChart(SHARES, show_parts=True)),
        label("Umschläge", "heading"),
        columns(*(EnvelopeCard(*envelope) for envelope in ENVELOPES)),
        actions=_month_switcher(),
    )


def _month_switcher() -> PeriodSwitcher:
    month = date(2026, 3, 1)
    switcher = PeriodSwitcher(format_month(month))

    def move(step: int) -> None:
        nonlocal month
        years, index = divmod(month.month - 1 + step, 12)
        month = date(month.year + years, index + 1, 1)
        switcher.set_text(format_month(month))

    switcher.moved.connect(move)
    return switcher


def data_page() -> QScrollArea:
    return page(
        "Tabellen und Listen",
        card("Tabelle", _transaction_table()),
        columns(
            card("Baum", _category_tree()),
            card("Liste", _account_list()),
        ),
        card(
            "Leere Ansicht",
            EmptyState(
                "import",
                "Noch keine Umsätze",
                "Importiere einen Kontoauszug als CSV-Datei.",
                Button("Umsätze importieren", Variant.PRIMARY, "import"),
            ),
        ),
    )


def _transaction_table() -> DataTable:
    table = DataTable()
    table.setModel(TransactionModel(table))
    table.setMinimumHeight(36 * 10 + 40)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    header = table.horizontalHeader()
    for column, width in enumerate((110, 200, 180, 170)):
        table.setColumnWidth(column, width)
    header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
    table.selectRow(1)
    return table


def _category_tree() -> QWidget:
    tree = QTreeWidget()
    tree.setHeaderLabels(["Kategorie", "März"])
    tree.setMinimumHeight(36 * 6 + 44)
    tree.headerItem().setTextAlignment(1, AMOUNT_ALIGNMENT)
    for name, amount, children in (
        ("Wohnen", "844.00", (("Miete", "780.00"), ("Strom", "64.00"))),
        ("Lebenshaltung", "108.34", (("Lebensmittel", "108.34"),)),
        ("Konsum", "141.50", (("Freizeit", "141.50"),)),
    ):
        parent = _tree_item(name, amount)
        parent.addChildren([_tree_item(*child) for child in children])
        tree.addTopLevelItem(parent)
    tree.topLevelItem(0).setExpanded(True)
    tree.header().setStretchLastSection(False)
    tree.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
    tree.setSelectionBehavior(QTableView.SelectionBehavior.SelectRows)
    return tree


def _tree_item(name: str, amount: str) -> QTreeWidgetItem:
    item = QTreeWidgetItem([name, format_amount(Decimal(amount))])
    item.setTextAlignment(1, AMOUNT_ALIGNMENT)
    return item


def _account_list() -> QListWidget:
    accounts = QListWidget()
    accounts.addItems(["Girokonto", "Kreditkarte", "Tagesgeld", "Gemeinschaftskonto"])
    accounts.setCurrentRow(0)
    return accounts
