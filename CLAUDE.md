# FinanceDashboard

Desktop app to analyze personal finance transactions.

Requirements are in `Software_requirements.md`. Refer to them by ID (e.g. IMP-5) and ask before deviating.

## Commands

Run from the project root. Use the virtual environment in `.venv`.

- Install: `.venv/Scripts/python -m pip install -e ".[dev]"`
- Run: `.venv/Scripts/python -m finance_dashboard`
- Run the design gallery: `.venv/Scripts/python -m finance_dashboard.frontend.gallery`
- Test: `.venv/Scripts/python -m pytest`
- Format: `.venv/Scripts/python -m black .` (also runs after Claude edits and on commit)

## Structure

- `src/finance_dashboard/backend/domain/`: data classes and business rules, standard library only, no I/O
- `src/finance_dashboard/backend/application/`: use cases and the interfaces they need (`ports.py`)
- `src/finance_dashboard/backend/adapters/`: implementations of the interfaces (bank formats, categorization algorithms, storage)
- `src/finance_dashboard/frontend/`: user interface
  - `design/`: design system (colors, theme, components), see `docs/design_system.md`
  - `gallery/`: sample app that shows all components
- `src/finance_dashboard/composition.py`: creates the adapters and connects them
- `tests/`: pytest tests

Imports point inward only: `frontend` and `adapters` → `application` → `domain`. The frontend never imports adapters, and the backend never imports the frontend or PySide6. `tests/test_architecture.py` checks this.

## Adding an import format (bank export)

A format is one module in `src/finance_dashboard/backend/adapters/formats/`. Modules there are found automatically (`formats/__init__.py`), so no other file changes (IMP-3). Steps:

1. Ask the user for a sample export, and only look at its header and the shape of its rows. Never copy real values into code, tests or commits.
2. Create `formats/<bank>.py`. It must define a module-level `FORMAT` with `name: str` (shown in the import dialog, unique) and `parse(content: bytes) -> Statement` (the `StatementFormat` protocol in `application/ports.py`).
3. Use the helpers in `adapters/csv_statements.py`:
   - `parse_table(content, encoding, COLUMNS, name, parse_row, delimiter=";")` finds the header row that equals `COLUMNS` exactly (lines above it are skipped), calls `parse_row(row: dict[str, str])` for every row and collects all problems (IMP-4).
   - `parse_date` (`DD.MM.YYYY`), `parse_amount` (`-1.234,56`), `require_euro`. Write private helpers for other layouts, as `trade_republic.py` does.
   - In `parse_row`, raise `ValueError` with a German message for an invalid row. Reject anything the layout does not clearly explain instead of guessing.
4. Return `Statement(transactions=tuple(...), closing_balance=Balance(amount, date) or None, account_iban="")` from `domain/statements.py`. Fill each `StatementTransaction`: amounts as `Decimal` in euros, negative for spending; text fields the export lacks are `""`. If the export has no balance, return `None`; the app then asks the user (IMP-6). Do not remove duplicates: the import does that (IMP-5).
5. A variant of an existing format reuses its class with other columns, see `gls_bank_category.py`.
6. Add `tests/test_<bank>.py` with made-up data, following `tests/test_trade_republic.py`: build rows from a helper, and test discovery (`FORMAT in available_formats()`), a parsed row, the balance, identical rows kept, all invalid rows reported with their line, and rejection of other files.
7. Describe the layout and its known limits in the module docstring, then run the tests.

Examples: `trade_republic.py` (comma-separated, no balance), `gls_bank.py` (balance per row), `gls_bank_2021.py` (balance in separate rows).

## Conventions

- Never commit real transaction data. Use made-up data in tests.

## Decisions

<!-- Record choices here as they are made, e.g. chart library, import formats. -->

- UI framework: PySide6 (Qt) with Qt Widgets.
- Storage: for now, keep all data in human-readable `.csv` files. No database or binary formats. Exception: internal data of a categorization algorithm.
- Data folder: `FinanceDashboard` in the user's local app data folder. The environment variable `FINANCE_DASHBOARD_DATA` overrides it, e.g. to try the app with made-up data.
- Charts: Qt Charts. It is deprecated in favor of Qt Graphs, so use it in one module only.
- Design: soft cards, light and dark theme, deep teal as main color, 32 px controls and 36 px rows. Views use the design system and define no colors of their own.
