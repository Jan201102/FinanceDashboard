"""Entry point: python -m finance_dashboard.frontend.gallery."""

import sys

from PySide6.QtCore import QLibraryInfo, QLocale, QTranslator
from PySide6.QtWidgets import QApplication

from finance_dashboard.frontend.design.theme import theme
from finance_dashboard.frontend.gallery.window import GalleryWindow


def main() -> int:
    app = QApplication(sys.argv)
    german = QLocale(QLocale.Language.German)
    QLocale.setDefault(german)
    translator = QTranslator(app)
    translations = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
    if translator.load(german, "qtbase", "_", translations):
        app.installTranslator(translator)  # texts of standard dialogs
    theme.install(app)
    window = GalleryWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
