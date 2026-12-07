"""Generates docs/architecture.svg. Layout is computed so boxes never overlap.

Update the module lists below when modules are added, then run from the project root:

    .venv/Scripts/python docs/make_architecture_diagram.py
"""

import math
from pathlib import Path
from xml.sax.saxutils import escape

OUT = Path(__file__).with_name("architecture.svg")

# Colors from frontend/design/tokens.py (light theme)
CANVAS = "#F7FAF9"
SURFACE = "#FFFFFF"
SUNKEN = "#F3F7F6"
BORDER = "#D3DEDC"
BORDER_STRONG = "#788A87"
TEXT = "#172321"
MUTED = "#506260"
ACCENT = "#0F6B73"
ACCENT_SOFT = "#D6EAEB"
LAYER = {
    "frontend": ("#EEF3FB", "#5B7FB8"),
    "application": ("#E6F2F2", ACCENT),
    "adapters": ("#F6F0FA", "#8A63A8"),
    "domain": ("#FBF5E6", "#A07A1E"),
    "entry": ("#F3F7F6", BORDER_STRONG),
}

SANS = "Segoe UI, Helvetica, Arial, sans-serif"
MONO = "Consolas, Menlo, 'DejaVu Sans Mono', monospace"
CHAR_W = 7.3  # width of one 13 px monospace character, generous
CHIP_H = 26
GAP = 8
PAD = 14
GROUP_TITLE = 30

svg = []


def rect(x, y, w, h, fill, stroke, rx=10, width=1.2, dash=None):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    svg.append(
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" '
        f'stroke="{stroke}" stroke-width="{width}"{d}/>'
    )


def text(x, y, s, size=13, color=TEXT, weight="normal", font=SANS, anchor="start"):
    svg.append(
        f'<text x="{x}" y="{y}" font-family="{font}" font-size="{size}" fill="{color}" '
        f'font-weight="{weight}" text-anchor="{anchor}">{escape(s)}</text>'
    )


def arrow(points, color=BORDER_STRONG, dash=None, width=1.6):
    """Polyline with an explicit arrowhead at the last point."""
    d = f' stroke-dasharray="{dash}"' if dash else ""
    pts = " ".join(f"{x},{y}" for x, y in points)
    (x1, y1), (x2, y2) = points[-2], points[-1]
    # shorten the line so it ends at the arrowhead's base
    ang = math.atan2(y2 - y1, x2 - x1)
    L, Wd = 10, 5
    bx, by = x2 - L * math.cos(ang), y2 - L * math.sin(ang)
    line_pts = points[:-1] + [(bx, by)]
    pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in line_pts)
    svg.append(
        f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="{width}"{d}/>'
    )
    lx, ly = bx + Wd * math.sin(ang), by - Wd * math.cos(ang)
    rx_, ry_ = bx - Wd * math.sin(ang), by + Wd * math.cos(ang)
    svg.append(
        f'<polygon points="{x2},{y2} {lx:.1f},{ly:.1f} {rx_:.1f},{ry_:.1f}" fill="{color}"/>'
    )


def group_height(n, cols):
    rows = -(-n // cols) if n else 0
    return GROUP_TITLE + rows * (CHIP_H + GAP) - (GAP if rows else 0) + PAD


def group(
    x, y, w, title, items, cols, h=None, stroke=BORDER, title_color=MUTED, fill=SURFACE
):
    h = h or group_height(len(items), cols)
    rect(x, y, w, h, fill, stroke, rx=8)
    text(x + 12, y + 20, title, size=12.5, color=title_color, weight="600")
    cw = (w - 2 * 12 - (cols - 1) * GAP) / cols
    for i, item in enumerate(items):
        r, c = divmod(i, cols)
        cx = x + 12 + c * (cw + GAP)
        cy = y + GROUP_TITLE + r * (CHIP_H + GAP)
        assert len(item) * CHAR_W + 12 <= cw, (item, cw)
        rect(cx, cy, cw, CHIP_H, SUNKEN, BORDER, rx=6, width=1)
        text(cx + cw / 2, cy + 17.5, item, size=13, font=MONO, anchor="middle")
    return h


def box(x, y, w, h, label, sub=None, fill=SURFACE, stroke=BORDER_STRONG, bold=True):
    rect(x, y, w, h, fill, stroke, rx=8, width=1.4)
    if sub:
        text(
            x + w / 2,
            y + h / 2 - 3,
            label,
            size=13.5,
            font=MONO,
            weight="bold" if bold else "normal",
            anchor="middle",
        )
        text(x + w / 2, y + h / 2 + 14, sub, size=11.5, color=MUTED, anchor="middle")
    else:
        text(
            x + w / 2,
            y + h / 2 + 5,
            label,
            size=13.5,
            font=MONO,
            weight="bold" if bold else "normal",
            anchor="middle",
        )


def layer(x, y, w, h, key, title, subtitle):
    fill, stroke = LAYER[key]
    rect(x, y, w, h, fill, stroke, rx=14, width=1.8)
    text(x + 16, y + 26, title, size=16, color=stroke, weight="bold", font=MONO)
    text(x + 16, y + 44, subtitle, size=12, color=MUTED)


# ---------------------------------------------------------------- geometry
M = 24
FE_X, FE_W = M, 530
COL_GAP = 56
APP_X, APP_W = FE_X + FE_W + COL_GAP, 320
AD_X, AD_W = APP_X + APP_W + COL_GAP, 320
W = AD_X + AD_W + M
IN = 16  # inner padding of a layer
HEADER = 58  # layer title + subtitle

TOP_Y = 64
TOP_H = 62
COLS_Y = TOP_Y + TOP_H + 56
STEP = 30  # vertical space for an arrow between groups

# ---------------------------------------------------------------- frontend contents
fe_iw = FE_W - 2 * IN
fe_blocks = []  # (height, draw-function)

views = [
    "accounts",
    "transactions",
    "unassigned",
    "categories",
    "analysis",
    "envelopes",
    "groups",
]
widgets = [
    "transaction_actions",
    "transaction_table",
    "table",
    "category_button",
    "account_filter",
    "message_area",
    "view",
    "background",
]
dialogs = [
    "import",
    "account",
    "name",
    "envelope",
    "share",
    "repayment",
    "refund",
    "deduction",
    "split",
    "settlement",
    "dialogs.py",
]
charts = ["__init__", "pie"]
presenters = [
    "accounts",
    "analysis",
    "categories",
    "columns",
    "envelopes",
    "formatting",
    "imports",
    "refunds",
    "sharing",
    "transactions",
]
design = [
    "tokens",
    "theme",
    "stylesheet",
    "controls",
    "display",
    "navigation",
    "tables",
    "charts",
    "dialogs",
    "formatting",
    "icons",
]
gallery = ["window", "component_pages", "finance_pages", "samples", "layout"]

SIDE_W = 170
MAIN_W = fe_iw - SIDE_W - 12

h_main = 40
h_views = group_height(len(views), 4)
h_widgets = group_height(len(widgets), 3)
h_dialogs = max(group_height(len(dialogs), 3), group_height(len(charts), 1))
h_pres = group_height(len(presenters), 4)
h_design = max(group_height(len(design), 3), group_height(len(gallery), 1))
fe_content = h_main + h_views + h_widgets + h_dialogs + h_pres + h_design + 5 * STEP
COL_H = HEADER + fe_content + IN

# ---------------------------------------------------------------- application contents
use_cases = [
    "account",
    "import",
    "category",
    "categorization",
    "analysis",
    "envelope",
    "refund",
    "deduction",
    "sharing",
]
h_services = 52
h_uc = group_height(len(use_cases), 2)
h_ledger = 52
h_ports = 52
h_support = group_height(2, 2)
app_fixed = h_services + h_uc + h_ledger + h_ports + h_support
app_step = (COL_H - HEADER - IN - app_fixed) / 4

# ---------------------------------------------------------------- adapters contents
formats = ["gls_bank", "gls_bank_2021", "gls_bank_category", "trade_republic"]
categorizers = ["known_counterparty", "word_statistics"]
storage = ["csv_repository", "codecs"]
ad_root = ["csv_statements", "plugins"]
h_formats = group_height(len(formats), 1)
h_cat = group_height(len(categorizers), 1)
h_storage = group_height(len(storage), 1)
h_root = group_height(len(ad_root), 1)
ad_fixed = h_formats + h_cat + h_storage + h_root
ad_step = (COL_H - HEADER - IN - ad_fixed) / 3

# ---------------------------------------------------------------- domain
DOM_Y = COLS_Y + COL_H + 64
dom_cat = ["categories", "analysis", "envelopes"]
dom_ledger = ["ledger", "refunds", "deductions", "sharing"]
dom_import = ["statements", "transactions", "accounts", "transfers"]
h_dom_groups = max(group_height(3, 3), group_height(4, 2))
DOM_H = HEADER + h_dom_groups + IN
LEGEND_Y = DOM_Y + DOM_H + 26
H = LEGEND_Y + 70

svg.append(
    f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
)
rect(0, 0, W, H, CANVAS, CANVAS, rx=0)
text(M, 38, "FinanceDashboard architecture", size=22, weight="bold")
text(
    W - M,
    38,
    "src/finance_dashboard/  ·  arrows point inward (tests/test_architecture.py)",
    size=12.5,
    color=MUTED,
    anchor="end",
)

# ---------------------------------------------------------------- top band: entry point
rect(
    M,
    TOP_Y,
    W - 2 * M,
    TOP_H,
    LAYER["entry"][0],
    LAYER["entry"][1],
    rx=12,
    width=1.2,
    dash="5 4",
)
text(M + 16, TOP_Y + 37, "start", size=13, color=MUTED, weight="600")
main_box = (FE_X + 190, TOP_Y + 11, 230, 40)
box(*main_box, "__main__.py", fill=SURFACE)
comp_box = (APP_X + 20, TOP_Y + 11, APP_W - 40, 40)
box(*comp_box, "composition.py", fill=SURFACE)
text(AD_X + 14, TOP_Y + 28, "creates the adapters and", size=12, color=MUTED)
text(AD_X + 14, TOP_Y + 44, "services and connects them", size=12, color=MUTED)

# ---------------------------------------------------------------- layers
layer(
    FE_X,
    COLS_Y,
    FE_W,
    COL_H,
    "frontend",
    "frontend/",
    "PySide6 user interface, German texts",
)
layer(
    APP_X,
    COLS_Y,
    APP_W,
    COL_H,
    "application",
    "backend/application/",
    "use cases and the ports they need",
)
layer(
    AD_X,
    COLS_Y,
    AD_W,
    COL_H,
    "adapters",
    "backend/adapters/",
    "implementations of the ports",
)
layer(
    M,
    DOM_Y,
    W - 2 * M,
    DOM_H,
    "domain",
    "backend/domain/",
    "data classes and business rules · standard library only, no I/O",
)

# ---------------------------------------------------------------- frontend
fx = FE_X + IN
y = COLS_Y + HEADER
fe_stroke = LAYER["frontend"][1]
fe_mid = fx + fe_iw / 2
main_window = (fx, y, fe_iw, h_main)
box(*main_window, "main_window.py", stroke=fe_stroke)
y += h_main
arrow([(fe_mid, y), (fe_mid, y + STEP)])
y += STEP
y_views = y
group(fx, y, fe_iw, "views  (*_view.py)", views, 4, stroke=fe_stroke)
y += h_views
arrow([(fe_mid, y), (fe_mid, y + STEP)])
y += STEP
y_widgets = y
group(fx, y, fe_iw, "shared widgets", widgets, 3)
y += h_widgets
arrow([(fx + MAIN_W / 2, y), (fx + MAIN_W / 2, y + STEP)])
y += STEP
group(
    fx, y, MAIN_W, "dialogs  (*_dialog.py, base: dialogs.py)", dialogs, 3, h=h_dialogs
)
group(fx + MAIN_W + 12, y, SIDE_W, "charts/  (ANA-6)", charts, 1, h=h_dialogs)
y += h_dialogs
arrow([(fe_mid, y), (fe_mid, y + STEP)])
y += STEP
group(fx, y, fe_iw, "presenters/  (table rows and texts, no widgets)", presenters, 4)
y += h_pres
arrow([(fx + MAIN_W / 2, y), (fx + MAIN_W / 2, y + STEP)])
y += STEP
y_design = y
group(
    fx, y, MAIN_W, "design/  (design system)", design, 3, h=h_design, stroke=fe_stroke
)
group(fx + MAIN_W + 12, y, SIDE_W, "gallery/", gallery, 1, h=h_design)

# ---------------------------------------------------------------- application
ax = APP_X + IN
aw = APP_W - 2 * IN
amid = ax + aw / 2
app_stroke = LAYER["application"][1]
y = COLS_Y + HEADER
box(
    ax,
    y,
    aw,
    h_services,
    "services.py",
    "all use cases in one object",
    stroke=app_stroke,
)
y += h_services
arrow([(amid, y), (amid, y + app_step)])
y += app_step
y_uc = y
group(ax, y, aw, "use cases  (*_service.py)", use_cases, 2, stroke=app_stroke)
y += h_uc
arrow([(amid, y), (amid, y + app_step)])
y += app_step
box(
    ax,
    y,
    aw,
    h_ledger,
    "ledger_service.py",
    "own shares, refunds, settlement dates",
    fill=ACCENT_SOFT,
    stroke=app_stroke,
)
y += h_ledger
arrow([(amid, y), (amid, y + app_step)])
y += app_step
y_ports = y
box(
    ax,
    y,
    aw,
    h_ports,
    "ports.py",
    "interfaces: repository, formats, categorizers",
    fill=SURFACE,
    stroke=ACCENT,
)
y += h_ports + app_step
group(ax, y, aw, "shared", ["settings", "errors"], 2)

# ---------------------------------------------------------------- adapters
dx = AD_X + IN
dw = AD_W - 2 * IN
ad_stroke = LAYER["adapters"][1]
y = COLS_Y + HEADER
ad_groups = []
for title, items, h in [
    ("formats/  (bank exports, IMP-3)", formats, h_formats),
    ("categorizers/  (ALG-5)", categorizers, h_cat),
    ("storage/  (CSV files, GEN-4)", storage, h_storage),
]:
    group(dx, y, dw, title, items, 1, stroke=ad_stroke)
    ad_groups.append((y, h))
    y += h + ad_step
y_root = y
group(dx, y, dw, "helpers  (adapters/*.py)", ad_root, 1)

# ---------------------------------------------------------------- domain groups
dy = DOM_Y + HEADER
dom_stroke = LAYER["domain"][1]
dgx = [
    (FE_X + IN, FE_W - 2 * IN, "categories and analysis", dom_cat, 3),
    (APP_X + IN, APP_W - 2 * IN, "ledger: own shares and links", dom_ledger, 2),
    (AD_X + IN, AD_W - 2 * IN, "imported data", dom_import, 2),
]
for gx, gw, title, items, cols in dgx:
    group(gx, dy, gw, title, items, cols, h=h_dom_groups, stroke=dom_stroke)
mid_dom = dy + h_dom_groups / 2
# inside domain: analysis -> ledger -> transactions
arrow([(FE_X + FE_W - IN, mid_dom), (APP_X + IN, mid_dom)])
arrow([(APP_X + APP_W - IN, mid_dom), (AD_X + IN, mid_dom)])

# ---------------------------------------------------------------- cross-layer arrows
col_bottom = COLS_Y + COL_H
# __main__ -> composition, __main__ -> main_window
mx, my, mw, mh = main_box
cx, cy, cw, ch = comp_box
arrow([(mx + mw, my + mh / 2), (cx, cy + ch / 2)])
arrow([(mx + mw - 40, my + mh), (mx + mw - 40, main_window[1])])
# composition -> application (services.py)
arrow([(cx + cw / 2, cy + ch), (cx + cw / 2, COLS_Y + HEADER)])
# composition -> adapters: right, down through the gap, right into adapters
gap2 = APP_X + APP_W + COL_GAP / 2
arrow(
    [
        (cx + cw, cy + ch / 2),
        (gap2, cy + ch / 2),
        (gap2, COLS_Y + 30),
        (AD_X, COLS_Y + 30),
    ]
)
# frontend -> application use cases
gap1_y = y_uc + h_uc / 2
arrow([(FE_X + FE_W, gap1_y), (APP_X, gap1_y)], color=TEXT)
text(
    FE_X + FE_W + COL_GAP / 2,
    gap1_y - 8,
    "calls",
    size=11.5,
    color=MUTED,
    anchor="middle",
)
# adapters -> ports.py (implements), dashed bus in the gap
bus_x = gap2
port_y = y_ports + h_ports / 2
for gy, gh in ad_groups:
    yy = gy + gh / 2
    svg.append(
        f'<polyline points="{AD_X + IN},{yy} {bus_x},{yy}" fill="none" stroke="{ACCENT}" '
        f'stroke-width="1.6" stroke-dasharray="6 4"/>'
    )
top_bus = ad_groups[0][0] + ad_groups[0][1] / 2
svg.append(
    f'<polyline points="{bus_x},{top_bus} {bus_x},{port_y - 0}" fill="none" stroke="{ACCENT}" '
    f'stroke-width="1.6" stroke-dasharray="6 4"/>'
)
arrow([(bus_x, port_y), (APP_X + APP_W - IN, port_y)], color=ACCENT, dash="6 4")
# layers -> domain
for x0, w0, label in [
    (FE_X, FE_W, "uses"),
    (APP_X, APP_W, "uses"),
    (AD_X, AD_W, "uses"),
]:
    ax_ = x0 + w0 / 2
    arrow([(ax_, col_bottom), (ax_, DOM_Y)], color=TEXT)
    text(ax_ + 8, (col_bottom + DOM_Y) / 2 + 4, label, size=11.5, color=MUTED)

# ---------------------------------------------------------------- legend
lx = M
arrow([(lx, LEGEND_Y), (lx + 46, LEGEND_Y)], color=TEXT)
text(lx + 56, LEGEND_Y + 4, "depends on (imports, calls)", size=12.5, color=MUTED)
arrow([(lx + 270, LEGEND_Y), (lx + 316, LEGEND_Y)], color=ACCENT, dash="6 4")
text(
    lx + 326,
    LEGEND_Y + 4,
    "implements an interface from ports.py",
    size=12.5,
    color=MUTED,
)
lx2 = lx + 620
arrow([(lx2, LEGEND_Y), (lx2 + 46, LEGEND_Y)])
text(
    lx2 + 56,
    LEGEND_Y + 4,
    "inside a layer: the upper block uses the lower one",
    size=12.5,
    color=MUTED,
)
text(
    M,
    LEGEND_Y + 32,
    "Chips are modules (.py omitted). Formats and categorizers are found automatically by plugins.py; "
    "the frontend never imports adapters.",
    size=12.5,
    color=MUTED,
)

svg.append("</svg>")
open(OUT, "w", encoding="utf-8", newline="\n").write("\n".join(svg) + "\n")
print(W, H)
