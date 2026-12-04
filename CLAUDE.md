# FinanceDashboard

Desktop app to analyze personal finance transactions.

Requirements are in `Software_requirements.md`. Refer to them by ID (e.g. IMP-5) and ask before deviating.

## Commands

Run from the project root. Use the virtual environment in `.venv`.

- Install: `.venv/Scripts/python -m pip install -e ".[dev]"`
- Run: `.venv/Scripts/python -m finance_dashboard`
- Test: `.venv/Scripts/python -m pytest`
- Format: `.venv/Scripts/python -m black .` (also runs after Claude edits and on commit)

## Structure

- `src/finance_dashboard/backend/`: transaction import, storage and analysis
- `src/finance_dashboard/frontend/`: user interface
- `tests/`: pytest tests

The frontend may import from the backend, never the other way round.

## Conventions

- Never commit real transaction data. Use made-up data in tests.

## Decisions

<!-- Record choices here as they are made, e.g. chart library, import formats. -->

- UI framework: PySide6 (Qt) with Qt Widgets.
- Storage: for now, keep all data in human-readable `.csv` files. No database or binary formats. Exception: internal data of a categorization algorithm.
