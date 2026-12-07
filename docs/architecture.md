# Architecture

![Architecture diagram](architecture.svg)

The app follows a layered architecture. Imports point inward only: `frontend` and `adapters` → `application` → `domain`. `tests/test_architecture.py` checks this.

| Layer | Folder | Contains | May import |
|---|---|---|---|
| Domain | `backend/domain/` | Data classes and business rules, standard library only, no I/O | nothing else in the app |
| Application | `backend/application/` | Use cases (`*_service.py`) and the interfaces they need (`ports.py`) | domain |
| Adapters | `backend/adapters/` | Bank formats, categorization algorithms, CSV storage | application, domain |
| Frontend | `frontend/` | PySide6 user interface | application, domain, never adapters |
| Start | `__main__.py`, `composition.py` | Creates the adapters and services and connects them | everything |

## How a request flows

1. `__main__.py` asks `composition.py` for the `Services` object and opens `main_window.py`.
2. A view calls a use case, e.g. `ledger_service` or `analysis_service`.
3. Most use cases read the ledger from `ledger_service`: the imported transactions together with the user's own data (categories, own shares, refunds, deductions, settlement dates).
4. Use cases load and save through the interfaces in `ports.py`. The CSV storage in `adapters/storage/` implements them.
5. Presenters turn domain objects into table rows and texts. Views show them with the components from `design/`.

## Extension points

- **Bank formats** (IMP-3): one module in `adapters/formats/`, found by `adapters/plugins.py`. See "Adding an import format" in `CLAUDE.md`.
- **Categorization algorithms** (ALG-5): one module in `adapters/categorizers/`, also found automatically.
- **Chart types** (ANA-6): one module in `frontend/charts/` that defines `CHART`, also found automatically.

## Updating the diagram

The diagram is generated. Change the module lists in `make_architecture_diagram.py`, then run from the project root:

```powershell
.venv/Scripts/python docs/make_architecture_diagram.py
```
