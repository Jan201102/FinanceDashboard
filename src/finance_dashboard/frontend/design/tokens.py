"""Design tokens: the only place that defines colors, sizes and spacing."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Colors:
    """The named colors of one theme. Use them by purpose, never by appearance."""

    canvas: str  # window background, behind the cards
    surface: str  # cards, inputs, menus
    surface_sunken: str  # quiet areas inside a card, e.g. table headers
    hover: str
    pressed: str
    border: str  # decorative lines and card edges
    border_strong: str  # edges that identify a control
    text: str
    text_muted: str
    text_disabled: str
    accent: str
    accent_hover: str
    accent_pressed: str
    accent_soft: str  # selection and the unfilled part of a meter
    on_accent: str
    positive: str  # income and success
    positive_soft: str
    warning: str
    warning_soft: str
    danger: str  # errors, deletion and overspending
    danger_hover: str
    danger_soft: str
    on_danger: str
    unassigned: str  # transactions without a category
    categories: tuple[str, ...]  # order checked for color blindness, do not change


LIGHT = Colors(
    canvas="#EAF1F0",
    surface="#FFFFFF",
    surface_sunken="#F3F7F6",
    hover="#EAF1F0",
    pressed="#DAE5E3",
    border="#D3DEDC",
    border_strong="#788A87",
    text="#172321",
    text_muted="#506260",
    text_disabled="#94A19F",
    accent="#0F6B73",
    accent_hover="#0B5960",
    accent_pressed="#08484E",
    accent_soft="#D6EAEB",
    on_accent="#FFFFFF",
    positive="#1A7340",
    positive_soft="#DDF1E4",
    warning="#845600",
    warning_soft="#FBEFD3",
    danger="#B23A2E",
    danger_hover="#962E24",
    danger_soft="#FBE5E2",
    on_danger="#FFFFFF",
    unassigned="#8B9997",
    categories=(
        "#00B894",
        "#F2A600",
        "#EE7FAC",
        "#008A17",
        "#6A4CE2",
        "#EC4647",
        "#257DE0",
        "#F47230",
    ),
)

DARK = Colors(
    canvas="#101817",
    surface="#1A2423",
    surface_sunken="#202C2A",
    hover="#263432",
    pressed="#30403E",
    border="#2E3C3A",
    border_strong="#728683",
    text="#E6EDEC",
    text_muted="#A5B5B2",
    text_disabled="#647270",
    accent="#5CBCC4",
    accent_hover="#79CCD3",
    accent_pressed="#48A7AF",
    accent_soft="#1D4347",
    on_accent="#06282B",
    positive="#6CCB8A",
    positive_soft="#1C3B29",
    warning="#E3B34D",
    warning_soft="#3D3119",
    danger="#F0887B",
    danger_hover="#F5A399",
    danger_soft="#48251F",
    on_danger="#3A0E08",
    unassigned="#7C8C89",
    categories=(
        "#00A888",
        "#D28E05",
        "#E24D8B",
        "#0AAC23",
        "#9887EF",
        "#EB6263",
        "#338CED",
        "#E76624",
    ),
)


class Space:
    """Distances in pixels, all multiples of 4."""

    XS = 4
    S = 8
    M = 12
    L = 16
    XL = 24
    XXL = 32


class Radius:
    SMALL = 5  # checkboxes, menu entries
    CONTROL = 8  # buttons and inputs
    CARD = 12


class Size:
    CONTROL = 32  # height of buttons and inputs
    ROW = 36  # height of table and list rows
    # Multiples of 4 are whole pixels at 125, 150 and 175 % scaling, so icons
    # stay sharp.
    ICON = 16
    DOT = 12  # mark of a category
    SIDEBAR = 208
    RING = 300  # width and height of a ring chart, the same in every window size


class FontSize:
    CAPTION = 12
    BODY = 14
    HEADING = 16
    TITLE = 24
    DISPLAY = 32


FONT_FAMILIES = ("Segoe UI Variable Text", "Segoe UI")
