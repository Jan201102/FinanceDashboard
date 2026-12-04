"""Checks the design system: readable colors, formats and component behavior."""

from datetime import date
from decimal import Decimal

import pytest
from PySide6.QtWidgets import QApplication, QDoubleSpinBox, QLineEdit, QWidget

from finance_dashboard.frontend.design.controls import (
    Button,
    ComboBox,
    DateEdit,
    FormField,
    IconButton,
    SegmentedControl,
)
from finance_dashboard.frontend.design.dialogs import DeleteDialog
from finance_dashboard.frontend.design.formatting import format_amount, format_month
from finance_dashboard.frontend.design.theme import ThemeMode, theme
from finance_dashboard.frontend.design.tokens import DARK, LIGHT, Size
from finance_dashboard.frontend.gallery.window import PAGES, GalleryWindow

TEXT_CONTRAST = 4.5  # WCAG 2.2 AA for text
CONTROL_CONTRAST = 3.0  # WCAG 2.2 AA for parts of controls
BACKGROUNDS_OF = {
    "text": (
        "canvas",
        "surface",
        "surface_sunken",
        "hover",
        "pressed",
        "accent_soft",
        "positive_soft",
        "warning_soft",
        "danger_soft",
    ),
    "text_muted": ("canvas", "surface", "surface_sunken", "hover"),
    "on_accent": ("accent", "accent_hover", "accent_pressed"),
    "on_danger": ("danger", "danger_hover"),
    "accent": ("surface", "hover", "pressed", "accent_soft"),
    "positive": ("surface", "positive_soft", "accent_soft"),
    "warning": ("warning_soft",),
    "danger": ("surface", "danger_soft"),
}
CONTROL_BACKGROUNDS_OF = {
    "border_strong": ("surface", "canvas"),
    "accent": ("canvas", "accent_soft"),
}


def luminance(color):
    channels = [int(color[start : start + 2], 16) / 255 for start in (1, 3, 5)]
    red, green, blue = (
        value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4
        for value in channels
    )
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast(first, second):
    darker, lighter = sorted((luminance(first), luminance(second)))
    return (lighter + 0.05) / (darker + 0.05)


@pytest.fixture(scope="module")
def app():
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("QT_QPA_PLATFORM", "offscreen")
        app = QApplication.instance() or QApplication([])
    theme.install(app, ThemeMode.LIGHT)
    return app


@pytest.mark.parametrize("colors", [LIGHT, DARK], ids=["light", "dark"])
@pytest.mark.parametrize(
    ("backgrounds_of", "minimum"),
    [(BACKGROUNDS_OF, TEXT_CONTRAST), (CONTROL_BACKGROUNDS_OF, CONTROL_CONTRAST)],
    ids=["text", "controls"],
)
def test_colors_have_enough_contrast(colors, backgrounds_of, minimum):
    too_low = {}
    for foreground, backgrounds in backgrounds_of.items():
        for background in backgrounds:
            ratio = contrast(getattr(colors, foreground), getattr(colors, background))
            if ratio < minimum:
                too_low[foreground, background] = round(ratio, 2)
    assert too_low == {}


@pytest.mark.parametrize(
    ("amount", "show_plus", "expected"),
    [
        ("1234567.5", False, "1.234.567,50 €"),
        ("-42.17", False, "−42,17 €"),
        ("2450", True, "+2.450,00 €"),
        ("0", True, "0,00 €"),
    ],
)
def test_format_amount(amount, show_plus, expected):
    assert format_amount(Decimal(amount), show_plus=show_plus) == expected


def test_format_month():
    assert format_month(date(2026, 3, 1)) == "März 2026"


def test_controls_have_the_same_height(app):
    controls = [
        Button("Text"),
        IconButton("edit", "Bearbeiten"),
        SegmentedControl(["Monat", "Jahr"]),
        QLineEdit(),
        ComboBox(["Wohnen"]),
        DateEdit(),
        QDoubleSpinBox(),
    ]
    heights = {}
    for control in controls:
        control.adjustSize()
        heights[type(control).__name__] = control.height()
    assert set(heights.values()) == {Size.CONTROL}, heights


def test_form_field_shows_the_error_instead_of_the_hint(app):
    field = FormField("Budget", QLineEdit(), "Pro Monat")
    field.set_error("Gib einen Betrag ein.")
    assert field.field.property("invalid") is True
    assert field._message.text() == "Gib einen Betrag ein."
    field.set_error("")
    assert field.field.property("invalid") is False
    assert field._message.text() == "Pro Monat"


def test_delete_dialog_cancels_by_default(app):
    parent = QWidget()
    dialog = DeleteDialog(parent, "Löschen?", "Das ist endgültig.")
    texts = {button.text() for button in dialog.buttons()}
    assert texts == {"Löschen", "Abbrechen"}
    assert dialog.defaultButton() is dialog.cancel_button
    assert dialog.escapeButton() is dialog.cancel_button


def test_gallery_shows_all_pages_in_both_themes(app):
    window = GalleryWindow()
    for mode, colors in ((ThemeMode.DARK, DARK), (ThemeMode.LIGHT, LIGHT)):
        theme.set_mode(mode)
        assert theme.colors is colors
        for index in range(len(PAGES)):
            window.sidebar.setCurrentRow(index)
            assert window.pages.currentIndex() == index
            assert not window.grab().isNull()
