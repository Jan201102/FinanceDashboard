"""Builds the Qt style sheet for all standard widgets from the design tokens."""

from collections.abc import Callable
from dataclasses import asdict
from string import Template

from finance_dashboard.frontend.design.tokens import (
    FONT_FAMILIES,
    Colors,
    FontSize,
    Radius,
    Size,
)

# Heights are content heights: Qt adds padding and border. A focused control has a
# border of 2 px instead of 1 px, so its padding and height shrink to compensate.
_TEMPLATE = Template("""
/* Text. Windows has its own, smaller font for these widgets. */
QAbstractItemView, QMenu, QMenuBar, QMessageBox, QMessageBox QLabel, QStatusBar,
QToolButton { font-family: $font_families; font-size: ${font_body}px; }
QLabel { background: transparent; }
QLabel:disabled { color: $text_disabled; }
QLabel[role="display"] { font-size: ${font_display}px; font-weight: 600; }
QLabel[role="title"] { font-size: ${font_title}px; font-weight: 600; }
QLabel[role="heading"] { font-size: ${font_heading}px; font-weight: 600; }
QLabel[role="strong"] { font-weight: 600; }
QLabel[role="muted"] { color: $text_muted; }
QLabel[role="caption"] { color: $text_muted; font-size: ${font_caption}px; }
QLabel[role="error"] { color: $danger; font-size: ${font_caption}px; }
QLabel[tone="positive"] { color: $positive; }
QLabel[tone="danger"] { color: $danger; }
QToolTip {
    background: $text; color: $surface; border: none; padding: 5px 8px;
    font-family: $font_families; font-size: ${font_caption}px;
}

/* Containers */
QFrame[role="card"], QGroupBox {
    background: $surface;
    border: 1px solid $border;
    border-radius: ${radius_card}px;
}
QFrame[role="divider"] { background: $border; border: none; max-height: 1px; }
QGroupBox { margin-top: 28px; padding: 12px; }
QGroupBox::title {
    subcontrol-origin: margin; subcontrol-position: top left;
    padding: 0 0 6px 2px; color: $text;
}
QScrollArea, QWidget[role="page"] { background: transparent; border: none; }
QSplitter::handle { background: transparent; }
QSplitter::handle:hover { background: $accent_soft; }
QSplitter::handle:horizontal { width: 12px; }
QSplitter::handle:vertical { height: 12px; }

/* Buttons. A QPushButton without a variant is a secondary button. */
QPushButton {
    background: $surface; color: $text;
    border: 1px solid $border_strong; border-radius: ${radius_control}px;
    padding: 0 14px; min-height: ${control}px;
}
QPushButton:hover { background: $hover; }
QPushButton:pressed { background: $pressed; }
QPushButton:focus {
    border: 2px solid $accent; padding: 0 13px; min-height: ${control_focus}px;
}
QPushButton:disabled {
    color: $text_disabled; background: $surface_sunken; border-color: $border;
}
QPushButton[variant="primary"] {
    background: $accent; color: $on_accent; border-color: $accent; font-weight: 600;
}
QPushButton[variant="primary"]:hover {
    background: $accent_hover; border-color: $accent_hover;
}
QPushButton[variant="primary"]:pressed {
    background: $accent_pressed; border-color: $accent_pressed;
}
QPushButton[variant="primary"]:focus {
    border-color: $text;
}
QPushButton[variant="danger"] {
    background: $danger; color: $on_danger; border-color: $danger; font-weight: 600;
}
QPushButton[variant="danger"]:hover, QPushButton[variant="danger"]:pressed {
    background: $danger_hover; border-color: $danger_hover;
}
QPushButton[variant="danger"]:focus { border-color: $text; }
QPushButton[variant="ghost"] {
    background: transparent; color: $accent; border-color: transparent;
    font-weight: 600;
}
QPushButton[variant="ghost"]:hover { background: $hover; }
QPushButton[variant="ghost"]:pressed { background: $pressed; }
QPushButton[variant="ghost"]:focus { border-color: $accent; }
QPushButton[variant="primary"]:disabled, QPushButton[variant="danger"]:disabled {
    color: $text_disabled; background: $pressed; border-color: $pressed;
}
QPushButton[variant="ghost"]:disabled {
    color: $text_disabled; background: transparent;
}
QPushButton[legend="true"] {
    color: $text; font-weight: 400; text-align: left; padding: 0 8px;
}
QPushButton[legend="true"][highlighted="true"] { background: $hover; }
QPushButton[hasMenu="true"] { padding-right: 30px; }
QPushButton::menu-indicator {
    image: url("$icon_down"); width: 16px; height: 16px;
    subcontrol-origin: padding; subcontrol-position: center right; right: 8px;
}

QToolButton {
    background: transparent; color: $text;
    border: 1px solid transparent; border-radius: ${radius_control}px;
    padding: 0 6px; min-width: 18px;
    min-height: ${control}px; max-height: ${control}px;
}
QToolButton:hover { background: $hover; }
QToolButton:pressed { background: $pressed; }
QToolButton:checked { background: $accent_soft; }
QToolButton:focus { border-color: $accent; }
QToolButton:disabled { color: $text_disabled; }
QToolButton::menu-indicator { image: none; }
QLineEdit QToolButton {
    border: none; padding: 0; min-height: 0; min-width: 0;
}

QFrame[role="segments"] {
    background: $surface_sunken; border: 1px solid $border;
    border-radius: ${radius_control}px;
}
QFrame[role="segments"] QPushButton {
    background: transparent; color: $text_muted; border: 1px solid transparent;
    border-radius: 6px; min-height: 24px; padding: 0 12px;
}
QFrame[role="segments"] QPushButton:hover { color: $text; }
QFrame[role="segments"] QPushButton:checked {
    background: $accent_soft; color: $text; border-color: $accent;
}
QFrame[role="segments"] QPushButton:focus { border-color: $text; }

/* Inputs */
QLineEdit, QComboBox, QAbstractSpinBox, QPlainTextEdit, QTextEdit {
    background: $surface; color: $text;
    border: 1px solid $border_strong; border-radius: ${radius_control}px;
    selection-background-color: $accent; selection-color: $on_accent;
}
QLineEdit, QPlainTextEdit, QTextEdit { placeholder-text-color: $text_muted; }
QLineEdit, QComboBox, QAbstractSpinBox { min-height: ${control}px; padding: 0 9px; }
QComboBox { padding: 0 11px; }
QAbstractSpinBox { max-height: ${control}px; }
QPlainTextEdit, QTextEdit { padding: 6px; }
QLineEdit:hover, QComboBox:hover, QAbstractSpinBox:hover,
QPlainTextEdit:hover, QTextEdit:hover { border-color: $text_muted; }
QLineEdit:focus, QComboBox:focus, QAbstractSpinBox:focus {
    border: 2px solid $accent; padding: 0 8px; min-height: ${control_focus}px;
}
QComboBox:focus { padding: 0 10px; }
QAbstractSpinBox:focus { max-height: ${control_focus}px; }
QPlainTextEdit:focus, QTextEdit:focus { border: 2px solid $accent; padding: 5px; }
QLineEdit[invalid="true"], QComboBox[invalid="true"],
QAbstractSpinBox[invalid="true"] { border-color: $danger; }
QLineEdit:read-only { background: $surface_sunken; border-color: $border; }
QLineEdit:disabled, QComboBox:disabled, QAbstractSpinBox:disabled,
QPlainTextEdit:disabled, QTextEdit:disabled {
    color: $text_disabled; background: $surface_sunken; border-color: $border;
}
QAbstractSpinBox QLineEdit, QComboBox QLineEdit,
QAbstractSpinBox QLineEdit:focus, QComboBox QLineEdit:focus {
    border: none; padding: 0; min-height: 0; background: transparent;
}
QComboBox { combobox-popup: 0; }
QComboBox::drop-down, QDateEdit::drop-down {
    subcontrol-origin: padding; subcontrol-position: center right;
    width: 28px; border: none;
}
QComboBox::down-arrow { image: url("$icon_down"); width: 16px; height: 16px; }
QDateEdit::down-arrow { image: url("$icon_calendar"); width: 16px; height: 16px; }
QComboBox QAbstractItemView {
    background: $surface; border: 1px solid $border;
    border-radius: ${radius_control}px; padding: 4px;
}
QComboBox QAbstractItemView::item {
    min-height: 30px; padding: 0 8px; border-radius: ${radius_small}px;
}
QSpinBox::up-button, QDoubleSpinBox::up-button {
    subcontrol-origin: padding; subcontrol-position: top right;
    width: 26px; height: 15px; border: none;
}
QSpinBox::down-button, QDoubleSpinBox::down-button {
    subcontrol-origin: padding; subcontrol-position: bottom right;
    width: 26px; height: 15px; border: none;
}
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {
    image: url("$icon_up"); width: 12px; height: 12px;
}
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {
    image: url("$icon_down"); width: 12px; height: 12px;
}

/* Choices */
QCheckBox, QRadioButton { background: transparent; spacing: 8px; min-height: 24px; }
QCheckBox:disabled, QRadioButton:disabled { color: $text_disabled; }
QCheckBox::indicator, QGroupBox::indicator, QAbstractItemView::indicator {
    width: 16px; height: 16px; background: $surface;
    border: 1px solid $border_strong; border-radius: ${radius_small}px;
}
QRadioButton::indicator {
    width: 16px; height: 16px; background: $surface;
    border: 1px solid $border_strong; border-radius: 9px;
}
QCheckBox::indicator:hover, QRadioButton::indicator:hover { background: $hover; }
QCheckBox::indicator:focus, QRadioButton::indicator:focus { border-color: $accent; }
QCheckBox::indicator:checked, QGroupBox::indicator:checked,
QAbstractItemView::indicator:checked {
    background: $accent; border-color: $accent; image: url("$icon_check");
}
QCheckBox::indicator:indeterminate {
    background: $accent; border-color: $accent; image: url("$icon_dash");
}
QRadioButton::indicator:checked {
    width: 8px; height: 8px; border: 5px solid $accent; background: $on_accent;
}
QCheckBox::indicator:checked:focus, QCheckBox::indicator:indeterminate:focus,
QRadioButton::indicator:checked:focus { border-color: $text; }
QCheckBox::indicator:disabled, QRadioButton::indicator:disabled {
    background: $surface_sunken; border-color: $border;
}
QCheckBox::indicator:checked:disabled { background: $text_disabled; }
QRadioButton::indicator:checked:disabled { border-color: $text_disabled; }

QSlider { background: transparent; min-height: 24px; }
QSlider::groove:horizontal { height: 4px; border-radius: 2px; background: $pressed; }
QSlider::sub-page:horizontal { border-radius: 2px; background: $accent; }
QSlider::handle:horizontal {
    width: 12px; height: 12px; margin: -6px 0; border-radius: 8px;
    background: $surface; border: 2px solid $accent;
}
QSlider::handle:horizontal:hover { background: $accent_soft; }
QSlider::handle:horizontal:focus { background: $accent; border-color: $text; }
QSlider::sub-page:horizontal:disabled { background: $text_disabled; }
QSlider::handle:horizontal:disabled { border-color: $text_disabled; }

QProgressBar {
    background: $accent_soft; border: none; border-radius: 4px;
    min-height: 8px; max-height: 8px;
}
QProgressBar::chunk { background: $accent; border-radius: 4px; }

/* Lists, trees and tables */
QAbstractItemView {
    background: $surface; color: $text; border: none; outline: none;
    selection-background-color: $accent_soft; selection-color: $text;
}
QListView::item, QTreeView::item { min-height: ${row}px; padding: 0 8px; }
QListView::item { border-radius: ${radius_control}px; }
QListView::item:hover, QTreeView::item:hover { background: $hover; }
QTableView::item { padding: 0 8px; border: none; border-bottom: 1px solid $border; }
QListView::item:selected, QTreeView::item:selected, QTableView::item:selected {
    background: $accent_soft; color: $text;
}
QTreeView::branch { background: transparent; }
QTreeView::branch:selected { background: $accent_soft; }
QTreeView::branch:has-children:closed { image: url("$icon_right"); }
QTreeView::branch:has-children:open { image: url("$icon_down"); }
QHeaderView { background: transparent; border: none; }
QHeaderView::section {
    background: $surface_sunken; color: $text_muted; border: none;
    border-bottom: 1px solid $border; padding: 0 11px; min-height: 34px;
    font-size: ${font_caption}px; font-weight: 600;
}
QHeaderView::section:hover { color: $text; }
QHeaderView::up-arrow { image: url("$icon_up"); width: 12px; height: 12px; }
QHeaderView::down-arrow { image: url("$icon_down"); width: 12px; height: 12px; }
QTableCornerButton::section { background: $surface_sunken; border: none; }

/* Navigation */
QListWidget[role="sidebar"] { background: transparent; }
QListWidget[role="sidebar"]::item {
    color: $text_muted; padding: 0 10px; margin-bottom: 2px;
}
QListWidget[role="sidebar"]::item:hover { background: $pressed; color: $text; }
QListWidget[role="sidebar"]::item:selected { background: $accent; color: $on_accent; }
QTabWidget::pane { border: none; border-top: 1px solid $border; top: -1px; }
QTabBar { background: transparent; }
QTabBar::tab {
    background: transparent; color: $text_muted; padding: 0 4px;
    min-height: 34px; margin-right: 20px;
    border: none; border-bottom: 2px solid transparent;
}
QTabBar::tab:hover { color: $text; }
QTabBar::tab:selected { color: $accent; border-bottom-color: $accent; }
QTabBar::tab:focus { background: $hover; }
QTabBar::tab:disabled { color: $text_disabled; }

QMenuBar { background: $canvas; padding: 2px 8px; }
QMenuBar::item {
    background: transparent; padding: 5px 10px; border-radius: ${radius_small}px;
}
QMenuBar::item:selected { background: $pressed; }
QMenu {
    background: $surface; border: 1px solid $border;
    border-radius: ${radius_control}px; padding: 5px;
}
QMenu::item {
    padding: 6px 24px 6px 10px; border-radius: ${radius_small}px;
    background: transparent;
}
QMenu::icon { padding-left: 10px; }
QMenu::item:selected { background: $accent_soft; }
QMenu::item:disabled { color: $text_disabled; background: transparent; }
QMenu::separator { height: 1px; background: $border; margin: 5px 8px; }
QMenu::indicator { width: 16px; height: 16px; margin-left: 8px; }
QMenu::indicator:checked { image: url("$icon_check_text"); }
QMenu::right-arrow { image: url("$icon_right"); width: 16px; height: 16px; }
QToolBar { background: transparent; border: none; spacing: 4px; icon-size: ${icon}px; }
QToolBar::separator { background: $border; width: 1px; margin: 6px; }
QStatusBar { background: $canvas; color: $text_muted; }
QStatusBar::item { border: none; }

QScrollBar { background: transparent; border: none; }
QScrollBar:vertical { width: 12px; }
QScrollBar:horizontal { height: 12px; }
QScrollBar::handle { background: $border_strong; border-radius: 3px; }
QScrollBar::handle:vertical { min-height: 32px; margin: 2px 3px; }
QScrollBar::handle:horizontal { min-width: 32px; margin: 3px 2px; }
QScrollBar::handle:hover { background: $text_muted; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }

/* Dialogs and calendar */
QDialog { background: $surface; }
QCalendarWidget QWidget#qt_calendar_navigationbar { background: $surface; }
QCalendarWidget QToolButton { font-weight: 600; }
QCalendarWidget QToolButton#qt_calendar_prevmonth {
    qproperty-icon: url("$icon_left");
}
QCalendarWidget QToolButton#qt_calendar_nextmonth {
    qproperty-icon: url("$icon_right");
}
QCalendarWidget QTableView::item { padding: 0; border: none; }
QCalendarWidget QAbstractItemView {
    selection-background-color: $accent; selection-color: $on_accent;
}

/* Components of the design system */
QFrame[role="banner"] { border: none; border-radius: ${radius_control}px; }
QFrame[role="banner"][level="info"] { background: $accent_soft; }
QFrame[role="banner"][level="success"] { background: $positive_soft; }
QFrame[role="banner"][level="warning"] { background: $warning_soft; }
QFrame[role="banner"][level="error"] { background: $danger_soft; }
QLabel[role="badge"] {
    background: $hover; color: $text_muted;
    border-radius: 11px; min-height: 22px; max-height: 22px; padding: 0 10px;
    font-size: ${font_caption}px; font-weight: 600;
}
QLabel[role="badge"][level="info"] { background: $accent_soft; color: $accent; }
QLabel[role="badge"][level="success"] { background: $positive_soft; color: $positive; }
QLabel[role="badge"][level="warning"] { background: $warning_soft; color: $warning; }
QLabel[role="badge"][level="error"] { background: $danger_soft; color: $danger; }
""")


def build_stylesheet(colors: Colors, icon_file: Callable[[str, str], str]) -> str:
    """Return the style sheet. `icon_file` returns the path of an icon in a color."""
    return _TEMPLATE.substitute(
        asdict(colors),
        font_families=", ".join(f'"{family}"' for family in FONT_FAMILIES),
        font_body=FontSize.BODY,
        font_display=FontSize.DISPLAY,
        font_title=FontSize.TITLE,
        font_heading=FontSize.HEADING,
        font_caption=FontSize.CAPTION,
        radius_small=Radius.SMALL,
        radius_control=Radius.CONTROL,
        radius_card=Radius.CARD,
        control=Size.CONTROL - 2,
        control_focus=Size.CONTROL - 4,
        row=Size.ROW,
        icon=Size.ICON,
        icon_up=icon_file("chevron-up", colors.text_muted),
        icon_down=icon_file("chevron-down", colors.text_muted),
        icon_left=icon_file("chevron-left", colors.text_muted),
        icon_right=icon_file("chevron-right", colors.text_muted),
        icon_calendar=icon_file("calendar", colors.text_muted),
        icon_check=icon_file("check", colors.on_accent),
        icon_check_text=icon_file("check", colors.text),
        icon_dash=icon_file("dash", colors.on_accent),
    )
