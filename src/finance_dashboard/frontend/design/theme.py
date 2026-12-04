"""Applies the light or dark theme to the application."""

from collections.abc import Callable
from enum import Enum
from pathlib import Path

from PySide6.QtCore import QObject, QSize, Qt, QTemporaryDir, Signal, Slot
from PySide6.QtGui import QAction, QColor, QFont, QIcon, QPalette
from PySide6.QtWidgets import QAbstractButton, QApplication

from finance_dashboard.frontend.design import icons
from finance_dashboard.frontend.design.stylesheet import build_stylesheet
from finance_dashboard.frontend.design.tokens import (
    DARK,
    FONT_FAMILIES,
    LIGHT,
    Colors,
    FontSize,
)


class ThemeMode(Enum):
    SYSTEM = "system"
    LIGHT = "light"
    DARK = "dark"


_SCHEMES = {
    ThemeMode.SYSTEM: Qt.ColorScheme.Unknown,
    ThemeMode.LIGHT: Qt.ColorScheme.Light,
    ThemeMode.DARK: Qt.ColorScheme.Dark,
}


class Theme(QObject):
    """The active theme. Components read `colors` and react to `changed`."""

    changed = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.colors = LIGHT
        self.mode = ThemeMode.SYSTEM
        self._icon_directory: QTemporaryDir | None = None

    def install(self, app: QApplication, mode: ThemeMode = ThemeMode.SYSTEM) -> None:
        """Style the application. Call once, before creating windows."""
        app.setStyle("Fusion")
        font = QFont(list(FONT_FAMILIES))
        font.setPixelSize(FontSize.BODY)
        app.setFont(font)
        self._icon_directory = QTemporaryDir()
        app.styleHints().colorSchemeChanged.connect(self._apply)
        self.set_mode(mode)

    def set_mode(self, mode: ThemeMode) -> None:
        self.mode = mode
        # This also switches the window title bar.
        QApplication.styleHints().setColorScheme(_SCHEMES[mode])
        self._apply()

    @Slot()
    def _apply(self) -> None:
        dark = self.mode is ThemeMode.DARK or (
            self.mode is ThemeMode.SYSTEM
            and QApplication.styleHints().colorScheme() is Qt.ColorScheme.Dark
        )
        self.colors = DARK if dark else LIGHT
        app = QApplication.instance()
        app.setPalette(_palette(self.colors))
        stylesheet = build_stylesheet(self.colors, self._icon_file)
        if app.styleSheet() != stylesheet:
            app.setStyleSheet(stylesheet)
            self.changed.emit()

    def icon(self, name: str, color: str, selected: str | None = None) -> QIcon:
        """Return an icon that is drawn for the exact size and scaling of the screen."""
        result = QIcon()
        for mode, mode_color in (
            (QIcon.Mode.Normal, color),
            (QIcon.Mode.Disabled, self.colors.text_disabled),
            (QIcon.Mode.Selected, selected or color),
        ):
            result.addFile(self._icon_file(name, mode_color), QSize(), mode)
        return result

    def _icon_file(self, name: str, color: str, stroke_width: float = 2) -> str:
        """Write the icon to a file, because Qt draws SVG icons only from files."""
        directory = Path(self._icon_directory.path())
        path = directory / f"{name}-{color.removeprefix('#')}-{stroke_width}.svg"
        if not path.exists():
            path.write_text(icons.svg(name, color, stroke_width), "utf-8")
        return path.as_posix()


theme = Theme()


class _ThemeListener(QObject):
    """Calls a function after each theme change, as long as its owner exists."""

    def __init__(self, owner: QObject, update: Callable[[], None]) -> None:
        super().__init__(owner)
        self._update = update
        theme.changed.connect(self.refresh)

    @Slot()
    def refresh(self) -> None:
        self._update()


def on_theme(owner: QObject, update: Callable[[], None]) -> None:
    """Run `update` now and after each theme change until `owner` is deleted."""
    _ThemeListener(owner, update)
    update()


def set_icon(
    target: QAbstractButton | QAction, name: str, color_name: str = "text"
) -> None:
    """Give a button or action an icon that follows the theme. Call once per target."""

    def update() -> None:
        target.setIcon(theme.icon(name, getattr(theme.colors, color_name)))

    on_theme(target, update)


def _palette(colors: Colors) -> QPalette:
    role = QPalette.ColorRole
    palette = QPalette()
    for color_role, color in {
        role.Window: colors.canvas,
        role.WindowText: colors.text,
        role.Base: colors.surface,
        role.AlternateBase: colors.surface_sunken,
        role.Text: colors.text,
        role.Button: colors.surface,
        role.ButtonText: colors.text,
        role.ToolTipBase: colors.text,
        role.ToolTipText: colors.surface,
        role.PlaceholderText: colors.text_muted,
        role.Highlight: colors.accent,
        role.HighlightedText: colors.on_accent,
        role.Accent: colors.accent,
        role.Link: colors.accent,
        role.LinkVisited: colors.accent,
        role.Light: colors.surface,
        role.Midlight: colors.hover,
        role.Mid: colors.border,
        role.Dark: colors.border_strong,
        role.Shadow: colors.border,
    }.items():
        palette.setColor(color_role, QColor(color))
    for color_role in (role.WindowText, role.Text, role.ButtonText):
        palette.setColor(
            QPalette.ColorGroup.Disabled, color_role, QColor(colors.text_disabled)
        )
    return palette
