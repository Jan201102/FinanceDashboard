"""Application entry point: python -m finance_dashboard."""

import sys

from PySide6.QtCore import QLibraryInfo, QLocale, QTranslator
from PySide6.QtWidgets import QApplication

from finance_dashboard.composition import (
    create_repositories,
    create_services,
    data_directory,
)
from finance_dashboard.frontend.design.theme import theme
from finance_dashboard.frontend.main_window import MainWindow


def main() -> int:
    app = QApplication(sys.argv)
    _use_german(app)
    theme.install(app)
    window = MainWindow(create_services(create_repositories(data_directory())))
    window.show()
    return app.exec()


def _use_german(app: QApplication) -> None:
    """Translate the texts of Qt itself, such as dialog buttons (GEN-2)."""
    QLocale.setDefault(QLocale(QLocale.Language.German, QLocale.Country.Germany))
    translator = QTranslator(app)
    directory = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
    if translator.load("qtbase_de", directory):
        app.installTranslator(translator)


if __name__ == "__main__":
    sys.exit(main())
