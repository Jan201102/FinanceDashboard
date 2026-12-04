import os

import pytest

os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402


@pytest.fixture(scope="session")
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def warnings(monkeypatch):
    """Collect warnings instead of waiting for the user to close them."""
    texts = []
    monkeypatch.setattr(
        QMessageBox, "warning", lambda parent, title, text: texts.append(text)
    )
    return texts
