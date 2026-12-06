"""Made-up data for the gallery."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from PySide6.QtCore import (
    QAbstractTableModel,
    QModelIndex,
    QPersistentModelIndex,
    Qt,
)
from PySide6.QtGui import QColor

from finance_dashboard.frontend.design.charts import CategoryPart, CategoryShare
from finance_dashboard.frontend.design.formatting import format_amount
from finance_dashboard.frontend.design.tables import AMOUNT_ALIGNMENT, category_dot
from finance_dashboard.frontend.design.theme import theme

UNASSIGNED = "Nicht zugeordnet"
CATEGORY_SLOTS = {
    "Wohnen": 0,
    "Lebenshaltung": 1,
    "Konsum": 2,
    "Einkommen": 3,
    UNASSIGNED: None,
}


@dataclass(frozen=True)
class SampleTransaction:
    day: date
    name: str
    purpose: str
    category: str
    amount: Decimal


TRANSACTIONS = [
    SampleTransaction(date(2026, 3, day), name, purpose, category, Decimal(amount))
    for day, name, purpose, category, amount in (
        (27, "Biomarkt Nord", "Einkauf 4471", "Lebenshaltung", "-42.17"),
        (26, "Kino am Park", "2 Karten", "Konsum", "-23.00"),
        (24, "Erika Beispiel", "Anteil Wocheneinkauf", UNASSIGNED, "31.40"),
        (21, "Fahrradladen Kette", "Rechnung 1182", "Konsum", "-118.50"),
        (18, "Bäckerei Krume", "Kartenzahlung", "Lebenshaltung", "-7.85"),
        (15, "Stadtwerke Musterstadt", "Abschlag Strom", "Wohnen", "-64.00"),
        (12, "Unbekannt GmbH", "Ref 88-201-5", UNASSIGNED, "-79.90"),
        (9, "Biomarkt Nord", "Einkauf 4398", "Lebenshaltung", "-58.32"),
        (3, "Hausverwaltung Linde", "Miete März", "Wohnen", "-780.00"),
        (1, "Muster AG", "Gehalt März", "Einkommen", "2450.00"),
    )
]

SHARES = [
    CategoryShare(
        "Wohnen",
        Decimal("844.00"),
        0,
        (
            CategoryPart("Miete", Decimal("780.00")),
            CategoryPart("Strom", Decimal("64.00")),
        ),
    ),
    CategoryShare(
        "Konsum",
        Decimal("141.50"),
        2,
        (
            CategoryPart("Fahrrad", Decimal("118.50")),
            CategoryPart("Kino", Decimal("23.00")),
        ),
    ),
    CategoryShare(
        "Lebenshaltung",
        Decimal("108.34"),
        1,
        (
            CategoryPart("Lebensmittel", Decimal("100.49")),
            CategoryPart("Bäckerei", Decimal("7.85")),
        ),
    ),
    CategoryShare(UNASSIGNED, Decimal("79.90"), None),
]

ENVELOPES = [
    ("Haushalt", Decimal("108.34"), Decimal("320")),
    ("Freizeit", Decimal("141.50"), Decimal("120")),
    ("Wohnen", Decimal("844.00"), Decimal("900")),
]


class TransactionModel(QAbstractTableModel):
    HEADERS = ("Datum", "Name", "Verwendungszweck", "Kategorie", "Betrag")
    CATEGORY, AMOUNT = 3, 4

    def rowCount(
        self, parent: QModelIndex | QPersistentModelIndex = QModelIndex()
    ) -> int:
        return 0 if parent.isValid() else len(TRANSACTIONS)

    def columnCount(
        self, parent: QModelIndex | QPersistentModelIndex = QModelIndex()
    ) -> int:
        return 0 if parent.isValid() else len(self.HEADERS)

    def headerData(
        self,
        section: int,
        orientation: Qt.Orientation,
        role: int = Qt.ItemDataRole.DisplayRole,
    ) -> object:
        if orientation is Qt.Orientation.Horizontal:
            if role == Qt.ItemDataRole.DisplayRole:
                return self.HEADERS[section]
            if role == Qt.ItemDataRole.TextAlignmentRole and section == self.AMOUNT:
                return AMOUNT_ALIGNMENT
        return None

    def data(
        self,
        index: QModelIndex | QPersistentModelIndex,
        role: int = Qt.ItemDataRole.DisplayRole,
    ) -> object:
        transaction = TRANSACTIONS[index.row()]
        column = index.column()
        if role == Qt.ItemDataRole.DisplayRole:
            return (
                f"{transaction.day:%d.%m.%Y}",
                transaction.name,
                transaction.purpose,
                transaction.category,
                format_amount(transaction.amount, show_plus=True),
            )[column]
        if role == Qt.ItemDataRole.DecorationRole and column == self.CATEGORY:
            return category_dot(CATEGORY_SLOTS[transaction.category])
        if role == Qt.ItemDataRole.TextAlignmentRole and column == self.AMOUNT:
            return AMOUNT_ALIGNMENT
        if role == Qt.ItemDataRole.ForegroundRole:
            if column == self.AMOUNT and transaction.amount > 0:
                return QColor(theme.colors.positive)
        return None
