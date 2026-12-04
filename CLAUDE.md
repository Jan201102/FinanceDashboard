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

## Conventions

- Never commit real transaction data. Use made-up data in tests.

## Decisions

<!-- Record choices here as they are made, e.g. chart library, import formats. -->

- UI framework: PySide6 (Qt) with Qt Widgets.
- Storage: for now, keep all data in human-readable `.csv` files. No database or binary formats. Exception: internal data of a categorization algorithm.
- Data folder: `FinanceDashboard` in the user's local app data folder. The environment variable `FINANCE_DASHBOARD_DATA` overrides it, e.g. to try the app with made-up data.
- Charts: Qt Charts. It is deprecated in favor of Qt Graphs, so use it in one module only.
- Design: soft cards, light and dark theme, deep teal as main color, 32 px controls and 36 px rows. Views use the design system and define no colors of their own.
