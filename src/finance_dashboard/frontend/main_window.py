"""Main application window."""

from PySide6.QtWidgets import QMainWindow


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Finance Dashboard")
        self.resize(1200, 800)
