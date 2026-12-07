import os

import pytest

os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from finance_dashboard.frontend.design.theme import ThemeMode, theme  # noqa: E402


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance() or QApplication([])
    theme.install(app, ThemeMode.LIGHT)
    return app


@pytest.fixture
def warnings(monkeypatch):
    """Collect warnings instead of waiting for the user to close them."""
    texts = []
    monkeypatch.setattr(
        QMessageBox, "warning", lambda parent, title, text, buttons: texts.append(text)
    )
    return texts
