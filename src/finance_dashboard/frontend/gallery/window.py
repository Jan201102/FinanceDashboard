"""Main window of the gallery."""

from PySide6.QtWidgets import (
    QHBoxLayout,
    QMainWindow,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from finance_dashboard.frontend.design.controls import Menu, SegmentedControl
from finance_dashboard.frontend.design.display import label
from finance_dashboard.frontend.design.navigation import Sidebar
from finance_dashboard.frontend.design.theme import ThemeMode, theme
from finance_dashboard.frontend.design.tokens import Space
from finance_dashboard.frontend.gallery import component_pages, finance_pages

PAGES = (
    ("overview", "Übersicht", finance_pages.overview_page),
    ("list", "Tabellen und Listen", finance_pages.data_page),
    ("palette", "Grundlagen", component_pages.foundations_page),
    ("pointer", "Schaltflächen", component_pages.actions_page),
    ("form", "Eingaben", component_pages.inputs_page),
    ("layers", "Karten und Bereiche", component_pages.containers_page),
    ("bell", "Rückmeldungen", component_pages.feedback_page),
)
MODES = (
    (ThemeMode.SYSTEM, "Auto"),
    (ThemeMode.LIGHT, "Hell"),
    (ThemeMode.DARK, "Dunkel"),
)


class GalleryWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("FinanceDashboard – Designsystem")
        self.resize(1200, 800)
        self.pages = QStackedWidget()
        for _, _, create_page in PAGES:
            self.pages.addWidget(create_page())
        self.sidebar = Sidebar([(icon, title) for icon, title, _ in PAGES])
        self.sidebar.currentRowChanged.connect(self.pages.setCurrentIndex)

        modes = [mode for mode, _ in MODES]
        mode_control = SegmentedControl(
            [title for _, title in MODES], modes.index(theme.mode)
        )
        mode_control.changed.connect(lambda index: theme.set_mode(modes[index]))

        side = QVBoxLayout()
        side.setSpacing(Space.S)
        side.addWidget(self.sidebar, 1)
        side.addWidget(label("Farbschema", "caption"))
        side.addWidget(mode_control)
        content = QWidget()
        layout = QHBoxLayout(content)
        layout.setContentsMargins(Space.L, Space.S, 0, Space.S)
        layout.setSpacing(Space.L)
        layout.addLayout(side)
        layout.addWidget(self.pages, 1)
        self.setCentralWidget(content)

        menu = Menu("&Datei", self)
        menu.addAction("Beenden", self.close)
        self.menuBar().addMenu(menu)
        self.statusBar().setSizeGripEnabled(False)
        self.statusBar().showMessage("Alle Daten sind erfunden.")
