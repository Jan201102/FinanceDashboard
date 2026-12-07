"""Place for a message inside a view or dialog."""

from PySide6.QtWidgets import QVBoxLayout, QWidget

from finance_dashboard.frontend.design.display import Banner, Level


class MessageArea(QWidget):
    """Shows one banner at a time, or nothing."""

    def __init__(self) -> None:
        super().__init__()
        self._banner: Banner | None = None
        self._text = ""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.hide()

    def text(self) -> str:
        return self._text

    def show_message(
        self, level: Level, title: str, text: str = "", action: QWidget | None = None
    ) -> None:
        self.clear()
        self._text = f"{title}\n{text}".strip()
        self._banner = Banner(level, title, text, action)
        self.layout().addWidget(self._banner)
        self.show()

    def clear(self) -> None:
        if self._banner is not None:
            self._banner.hide()
            self._banner.deleteLater()
            self._banner = None
        self._text = ""
        self.hide()
