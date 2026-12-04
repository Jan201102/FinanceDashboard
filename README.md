# FinanceDashboard
Build a Desktop app to analyze my finances


## Development setup

Requires Python 3.12 or newer. On Windows (PowerShell):

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
pre-commit install
```

Run the tests with `pytest`. Code is formatted with [black](https://black.readthedocs.io), automatically on each commit. If black changes a file, the commit stops: stage the changes and commit again.
