# Design system

The code is in `src/finance_dashboard/frontend/design/`. The gallery shows every component in both themes:

```powershell
python -m finance_dashboard.frontend.gallery
```

## Use it in a view

Install the theme once, before creating windows:

```python
app = QApplication(sys.argv)
theme.install(app)  # follows the Windows setting
```

After that, plain Qt widgets such as `QLineEdit`, `QCheckBox` and `QTabWidget` are styled without further code. Use these components where Qt has no suitable widget or needs extra setup:

| Module | Components |
|---|---|
| `controls.py` | `Button`, `IconButton`, `SegmentedControl`, `Switch`, `ComboBox`, `DateEdit`, `Menu`, `FormField` |
| `display.py` | `label`, `amount_label`, `Card`, `Divider`, `StatTile`, `Badge`, `Banner`, `EmptyState`, `Meter`, `EnvelopeCard` |
| `navigation.py` | `Sidebar`, `PeriodSwitcher` |
| `tables.py` | `DataTable`, `category_dot` |
| `charts.py` | `CategoryChart` (with an optional outer ring of subcategories in their category's color, mixed more toward the card color for each further part; hovering a subcategory highlights it and the legend row of its category) |
| `dialogs.py` | `DeleteDialog` |
| `formatting.py` | `format_amount`, `format_month` |

## Rules

**Color**
- Take colors from `theme.colors` and sizes from `tokens.py`. Never write a hex value in a view.
- Teal marks what the user can click or has selected. It never marks data.
- Green means income or success. Red means an error, deletion or overspending. Normal expenses use the text color.
- Never rely on color alone. Income has a plus sign, messages have an icon, and categories have their name beside the dot.
- A category keeps its color slot in all views. There are eight slots, and "Nicht zugeordnet" is gray. Their order keeps neighbors distinguishable with color blindness, so do not change it.

**Layout**
- Put content on cards and cards on the window background. Never put a card inside a card.
- Use the distances in `Space`: 16 px between cards and inside them, 12 px between items, 8 px between buttons.

**Actions**
- Use at most one primary button per view or dialog.
- Name buttons after what they do, e.g. "Anlegen" instead of "OK".
- Use the danger button only to confirm a deletion, usually through `DeleteDialog`.

**Text**
- Right-align amounts in tables and format them with `format_amount`.
- An error says what is wrong and what the user can do.

## Change it

- **Color or size:** edit `tokens.py`. `tests/test_design.py` checks the contrast of both themes and the height of controls.
- **Look of a Qt widget:** edit `stylesheet.py`.
- **New icon:** add its SVG paths to `icons.py`.
- **Widget that paints itself:** read `theme.colors` while painting. Use `on_theme` for anything that must be updated when the theme changes.

Add every new component to the gallery.
