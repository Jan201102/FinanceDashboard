"""Pages that show the single components in all their states."""

from dataclasses import fields

from PySide6.QtCore import QDate, Qt
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QGroupBox,
    QInputDialog,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QProgressBar,
    QRadioButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QSplitter,
    QTabWidget,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from finance_dashboard.frontend.design.controls import (
    Button,
    ComboBox,
    DateEdit,
    FormField,
    IconButton,
    Menu,
    SegmentedControl,
    Switch,
    Variant,
)
from finance_dashboard.frontend.design.dialogs import DeleteDialog
from finance_dashboard.frontend.design.display import (
    Badge,
    Banner,
    Divider,
    IconLabel,
    Level,
    label,
    set_style_property,
)
from finance_dashboard.frontend.design.icons import ICONS
from finance_dashboard.frontend.design.theme import on_theme, set_icon, theme
from finance_dashboard.frontend.design.tokens import Colors, Space
from finance_dashboard.frontend.gallery.layout import card, columns, page, row, stack


def foundations_page() -> QScrollArea:
    names = [field.name for field in fields(Colors) if field.name != "categories"]
    category_slots = range(len(theme.colors.categories))
    return page(
        "Grundlagen",
        card("Farben", _grid([_Swatch(name) for name in names], 5)),
        card(
            "Kategoriefarben",
            _grid([_Swatch("categories", slot) for slot in category_slots], 4),
        ),
        card(
            "Schrift",
            label("1.173,74 €", "display"),
            label("Seitentitel", "title"),
            label("Überschrift einer Karte", "heading"),
            label("Hervorgehobener Text", "strong"),
            label("Normaler Text für Tabellen, Formulare und Hinweise"),
            label("Zweitrangiger Text", "muted"),
            label("Bildunterschrift oder Hilfetext", "caption"),
        ),
        card("Symbole", _grid([_icon_sample(name) for name in ICONS], 6)),
    )


class _Swatch(QWidget):
    """A color with its name and its value in the active theme."""

    def __init__(self, name: str, slot: int | None = None) -> None:
        super().__init__()
        self._name = name
        self._slot = slot
        self._sample = QFrame()
        self._sample.setFixedHeight(36)
        self._value = label("", "caption")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)
        layout.addWidget(self._sample)
        layout.addWidget(QLabel(name if slot is None else f"{name}[{slot}]"))
        layout.addWidget(self._value)
        on_theme(self, self._update)

    def _update(self) -> None:
        value = getattr(theme.colors, self._name)
        color = value if self._slot is None else value[self._slot]
        self._value.setText(color)
        self._sample.setStyleSheet(
            f"background: {color}; border: 1px solid {theme.colors.border};"
            "border-radius: 8px;"
        )


def _icon_sample(name: str) -> QWidget:
    sample = QWidget()
    layout = row(IconLabel(name, "text"), label(name, "caption"))
    layout.setContentsMargins(0, 0, 0, 0)
    sample.setLayout(layout)
    return sample


def _grid(widgets: list[QWidget], column_count: int) -> QGridLayout:
    grid = QGridLayout()
    grid.setHorizontalSpacing(Space.L)
    grid.setVerticalSpacing(Space.M)
    for index, widget in enumerate(widgets):
        grid.addWidget(widget, *divmod(index, column_count))
    for column in range(column_count):
        grid.setColumnStretch(column, 1)
    return grid


def actions_page() -> QScrollArea:
    buttons = [
        Button("Importieren", Variant.PRIMARY, "import"),
        Button("Bearbeiten", Variant.SECONDARY, "edit"),
        Button("Alle anzeigen", Variant.GHOST),
        Button("Löschen", Variant.DANGER, "trash"),
    ]
    disabled = [
        Button("Importieren", Variant.PRIMARY, "import"),
        Button("Bearbeiten", Variant.SECONDARY, "edit"),
        Button("Alle anzeigen", Variant.GHOST),
        Button("Löschen", Variant.DANGER, "trash"),
    ]
    for button in disabled:
        button.setEnabled(False)
    menu_button = Button("Aktionen")
    menu_button.setMenu(_sample_menu(menu_button))
    return page(
        "Schaltflächen und Menüs",
        card(
            "Schaltflächen",
            row(*buttons),
            label("Deaktiviert", "muted"),
            row(*disabled),
        ),
        columns(
            card(
                "Symbolschaltflächen",
                row(
                    IconButton("edit", "Bearbeiten"),
                    IconButton("link", "Verknüpfen"),
                    IconButton("trash", "Löschen"),
                    IconButton("more", "Weitere Aktionen"),
                ),
            ),
            card("Menü", row(menu_button)),
        ),
        card("Auswahl zwischen Ansichten", row(SegmentedControl(["Monat", "Jahr"]))),
        card("Werkzeugleiste", _sample_toolbar()),
    )


def _sample_menu(parent: QWidget) -> Menu:
    menu = Menu(parent=parent)
    rename = QAction("Umbenennen", menu)
    rename.setShortcut(QKeySequence("F2"))
    set_icon(rename, "edit")
    link = QAction("Als Erstattung verknüpfen", menu)
    set_icon(link, "link")
    locked = QAction("Aufteilen", menu)
    locked.setEnabled(False)
    delete = QAction("Löschen", menu)
    set_icon(delete, "trash", "danger")
    menu.addActions([rename, link, locked])
    submenu = Menu("Kategorie", menu)
    for name in ("Wohnen", "Lebenshaltung", "Konsum"):
        submenu.addAction(name).setCheckable(True)
    submenu.actions()[1].setChecked(True)
    menu.addMenu(submenu)
    menu.addSeparator()
    menu.addAction(delete)
    return menu


def _sample_toolbar() -> QToolBar:
    toolbar = QToolBar()
    toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
    for text, icon in (("Neu", "plus"), ("Bearbeiten", "edit"), ("Löschen", "trash")):
        action = QAction(text, toolbar)
        set_icon(action, icon)
        toolbar.addAction(action)
    toolbar.insertSeparator(toolbar.actions()[2])
    return toolbar


def inputs_page() -> QScrollArea:
    search = QLineEdit()
    search.setPlaceholderText("Name oder Verwendungszweck")
    search.setClearButtonEnabled(True)
    search_action = QAction(search)
    set_icon(search_action, "search", "text_muted")
    search.addAction(search_action, QLineEdit.ActionPosition.LeadingPosition)
    invalid = FormField("Monatliches Budget", QLineEdit("12,3x"))
    invalid.set_error("Gib einen Betrag wie 120,00 ein.")
    disabled = QLineEdit("GLS Bank")
    disabled.setEnabled(False)
    read_only = QLineEdit("DE00 0000 0000 0000 0000 00")
    read_only.setReadOnly(True)
    amount = QDoubleSpinBox()
    amount.setRange(0, 100_000)
    amount.setGroupSeparatorShown(True)
    amount.setSuffix(" €")
    amount.setValue(1250)
    people = QSpinBox()
    people.setValue(3)
    day = DateEdit()
    day.setDate(QDate(2026, 3, 27))
    note = QPlainTextEdit()
    note.setPlaceholderText("Notiz")
    note.setFixedHeight(84)
    return page(
        "Eingaben",
        card(
            "Felder",
            columns(
                stack(
                    FormField("&Suche", search),
                    FormField(
                        "&Kontoname",
                        QLineEdit("Girokonto"),
                        "Erscheint in allen Filtern.",
                    ),
                    invalid,
                    FormField("Format (deaktiviert)", disabled),
                    FormField("IBAN (nur lesen)", read_only),
                ),
                stack(
                    FormField(
                        "K&ategorie",
                        ComboBox(["Wohnen", "Lebenshaltung", "Konsum", "Einkommen"]),
                    ),
                    FormField("&Datum", day),
                    FormField("&Betrag", amount),
                    FormField("&Personen", people),
                    FormField("&Notiz", note),
                ),
            ),
        ),
        columns(
            card("Kontrollkästchen", *_choices(QCheckBox)),
            card("Optionsfelder", *_choices(QRadioButton)),
            card("Schalter", *_switches()),
        ),
        card("Schieberegler", _slider()),
    )


def _choices(kind: type[QCheckBox] | type[QRadioButton]) -> list[QWidget]:
    selected, other, disabled = kind("Ausgewählt"), kind("Frei"), kind("Deaktiviert")
    selected.setChecked(True)
    disabled.setEnabled(False)
    if kind is QCheckBox:
        partial = QCheckBox("Teilweise")
        partial.setTristate(True)
        partial.setCheckState(Qt.CheckState.PartiallyChecked)
        return [selected, partial, other, disabled]
    return [selected, other, disabled]


def _switches() -> list[QWidget]:
    disabled = Switch("Deaktiviert")
    disabled.setEnabled(False)
    return [Switch("Eingeschaltet", checked=True), Switch("Ausgeschaltet"), disabled]


def _slider() -> QSlider:
    slider = QSlider(Qt.Orientation.Horizontal)
    slider.setAccessibleName("Beispielwert")
    slider.setValue(40)
    return slider


def containers_page() -> QScrollArea:
    tabs = QTabWidget()
    for title, text in (
        ("Gruppen", "WG und Urlaub"),
        ("Personen", "Erika Beispiel, Max Muster"),
        ("Erstattungen", "Keine offenen Erstattungen"),
    ):
        content = QWidget()
        layout = stack(label(text))
        layout.setContentsMargins(0, Space.L, 0, 0)
        content.setLayout(layout)
        tabs.addTab(content, title)

    group = QGroupBox("Konten")
    group_layout = QVBoxLayout(group)
    for name in ("Girokonto", "Kreditkarte"):
        group_layout.addWidget(QCheckBox(name))

    splitter = QSplitter()
    splitter.addWidget(card("Links", label("Ziehe am Zwischenraum.", "muted")))
    splitter.addWidget(card("Rechts", label("Beide Seiten ändern sich.", "muted")))
    splitter.setHandleWidth(Space.M)
    return page(
        "Karten und Bereiche",
        columns(
            card("Karte", label("Eine Karte fasst zusammen, was zusammengehört.")),
            card("Trennlinie", label("Oben"), Divider(), label("Unten")),
        ),
        card("Registerkarten", tabs),
        group,
        label("Geteilter Bereich", "heading"),
        splitter,
    )


def feedback_page() -> QScrollArea:
    progress = QProgressBar()
    progress.setValue(60)
    progress.setTextVisible(False)
    busy = QProgressBar()
    busy.setRange(0, 0)
    busy.setTextVisible(False)
    tooltip = Button("Mit der Maus zeigen")
    tooltip.setToolTip("Kurze Erklärung")
    return page(
        "Rückmeldungen",
        card(
            "Hinweise",
            Banner(
                Level.INFO, "3 Umsätze sind nicht zugeordnet", "Ordne sie jetzt zu."
            ),
            Banner(Level.SUCCESS, "48 Umsätze importiert"),
            Banner(
                Level.WARNING,
                "Umschlag „Freizeit“ ist überzogen",
                "Du hast 21,50 € mehr ausgegeben als geplant.",
            ),
            Banner(
                Level.ERROR,
                "Die Datei wurde nicht importiert",
                "Zeile 12 enthält kein gültiges Datum. Prüfe das gewählte Format.",
                Button("Format ändern"),
            ),
        ),
        columns(
            card(
                "Kennzeichen",
                row(
                    Badge("Umbuchung"),
                    Badge("Neu", Level.INFO),
                    Badge("Erstattet", Level.SUCCESS),
                ),
                row(Badge("Offen", Level.WARNING), Badge("Überzogen", Level.ERROR)),
            ),
            card(
                "Fortschritt",
                label("29 von 48 Umsätzen", "muted"),
                progress,
                label("Datei wird gelesen …", "muted"),
                busy,
            ),
        ),
        card("Dialoge", _dialog_buttons()),
        card("Kurzinfo", row(tooltip)),
    )


def _dialog_buttons() -> QWidget:
    result = QWidget()
    form = Button("Formular")
    form.clicked.connect(lambda: create_form_dialog(result).exec())
    confirm = Button("Löschen bestätigen")
    confirm.clicked.connect(lambda: create_delete_dialog(result).confirmed())
    text = Button("Texteingabe")
    text.clicked.connect(
        lambda: QInputDialog.getText(result, "Konto umbenennen", "Neuer Name")
    )
    file = Button("Datei wählen")
    file.clicked.connect(
        lambda: QFileDialog.getOpenFileName(
            result, "Kontoauszug wählen", "", "CSV-Dateien (*.csv)"
        )
    )
    layout = row(form, confirm, text, file)
    layout.setContentsMargins(0, 0, 0, 0)
    result.setLayout(layout)
    return result


def create_form_dialog(parent: QWidget) -> QDialog:
    dialog = QDialog(parent)
    dialog.setWindowTitle("Umschlag anlegen")
    dialog.setMinimumWidth(400)
    buttons = QDialogButtonBox()
    buttons.addButton("Abbrechen", QDialogButtonBox.ButtonRole.RejectRole)
    create = buttons.addButton("Anlegen", QDialogButtonBox.ButtonRole.AcceptRole)
    create.setDefault(True)
    set_style_property(create, "variant", Variant.PRIMARY.value)
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    layout = QVBoxLayout(dialog)
    layout.setContentsMargins(Space.XL, Space.XL, Space.XL, Space.XL)
    layout.setSpacing(Space.L)
    layout.addWidget(FormField("&Name", QLineEdit("Freizeit")))
    layout.addWidget(FormField("&Monatliches Budget", QLineEdit("120,00")))
    layout.addWidget(buttons)
    return dialog


def create_delete_dialog(parent: QWidget) -> DeleteDialog:
    return DeleteDialog(
        parent,
        "Kategorie „Konsum“ löschen?",
        "2 Umsätze sind danach nicht mehr zugeordnet.",
    )
