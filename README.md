# FinanceDashboard

A desktop app for analyzing your personal finances. Import the CSV exports of your bank accounts, sort transactions into categories, and see where your money goes. All data stays on your computer, in plain CSV files.

The user interface is in German. All screenshots show made-up data.

![Transactions](docs/screenshots/transactions.png)

## Features

### Import bank exports

Choose a CSV export, its format and the target account, and check the preview before importing. Transactions that were imported before are recognized, so overlapping exports never create duplicates. If a file has invalid rows, nothing is imported and each problem is shown with its line. Transfers between your own accounts are detected and count as neither income nor spending.

Supported formats: GLS Bank (current export, with or without the bank's category, and the 2021 "Umsatzanzeige") and Trade Republic. You can add your own format, see [Add an import format](#add-an-import-format-with-an-ai-agent).

![Import dialog with preview](docs/screenshots/import.png)

### Categories and automatic categorization

Organize spending and income in categories and subcategories. When you assign a category by hand, the app learns from it and categorizes new imports automatically. Transactions it is not sure about stay in "Nicht zugeordnet" for you to assign. You can choose the categorization algorithm.

![Categories](docs/screenshots/categories.png)

### Analysis

A donut chart shows your own spending per category for a month or a year, next to your total income. Click a category to see its subcategories, and limit the analysis to some accounts. Refunds reduce the spending of the original purchase, and money that others pay back to you does not count as income.

![Analysis](docs/screenshots/analysis.png)

### Envelope budgets

Give envelopes such as "Essen" or "Freizeit" a monthly budget and choose their categories. Each month shows what is spent, what is left and which envelopes are overspent.

![Envelope budgets](docs/screenshots/envelopes.png)

### Groups and shared expenses

Create groups such as a shared flat or a holiday, and add people to them. Share a payment equally or by amount, and link incoming payments as repayments. The app shows how much each person still owes you, and only your own share counts as your spending.

![Groups](docs/screenshots/groups.png)

### Light and dark theme

The app follows the light or dark theme of your system.

![Analysis in the dark theme](docs/screenshots/analysis_dark.png)

## Installation

### Windows: start with a double-click

1. Install [Python](https://www.python.org/downloads/) 3.12 or newer. In the installer, tick **Add python.exe to PATH**.
2. Download this project: on GitHub, click **Code** > **Download ZIP** and extract it, or clone it with Git.
3. Double-click `FinanceDashboard.bat` in the project folder.

The first start installs the app into the folder `.venv` and takes a few minutes. Later starts open the app right away. To find it more easily, right-click `FinanceDashboard.bat` and choose **Send to** > **Desktop (create shortcut)**.

If dependencies change in a new version, delete the folder `.venv` once; the next start installs them again.

### With the command line

You need [Python](https://www.python.org/downloads/) 3.12 or newer and [Git](https://git-scm.com/downloads). The commands below are for Windows PowerShell. On macOS and Linux, use `python3` instead of `py`, and `.venv/bin/` instead of `.venv\Scripts\`.

```powershell
git clone https://github.com/Jan201102/FinanceDashboard.git
cd FinanceDashboard
py -m venv .venv
.venv\Scripts\python -m pip install -e .
```

## Running the app

Double-click `FinanceDashboard.bat`, or run:

```powershell
.venv\Scripts\python -m finance_dashboard
```

To start:

1. Under **Konten**, create an account for each bank account.
2. Under **Umsätze**, click **Importieren** and select a CSV export from your bank.
3. Assign categories to a few transactions. The app learns from them and categorizes the rest.

The app saves its data in the folder `FinanceDashboard` in your local app data folder (on Windows `%LOCALAPPDATA%\FinanceDashboard`). Back up this folder to keep your data. To try the app without touching your real data, point the environment variable `FINANCE_DASHBOARD_DATA` to another folder:

```powershell
$env:FINANCE_DASHBOARD_DATA = "C:\Temp\finance-test"
.venv\Scripts\python -m finance_dashboard
```

## Add an import format with an AI agent

Each bank format is one small Python module, and the app finds new modules automatically. [CLAUDE.md](CLAUDE.md) describes step by step how to write one, so an AI coding agent such as [Claude Code](https://claude.com/claude-code) can add a format for your bank with little help.

1. Install the development tools (see [Development](#development)).
2. Download a CSV export from your bank.
3. Start the agent in the project folder and ask it, for example:

   > Add an import format for the CSV export of Musterbank. Here is the header and one row with the values changed: `…`

   Give the agent only the column header and the shape of a row, with made-up values. Do not give it your real transactions, and never commit them.
4. The agent writes the module and its tests and runs them. Restart the app, for example with `FinanceDashboard.bat`: the new format appears in the import dialog.

If you use Claude Code, the project agent `backend-developer` in `.claude/agents/` is suited for this task.

To write a format by hand, follow the same steps in [CLAUDE.md](CLAUDE.md#adding-an-import-format-bank-export), or use [trade_republic.py](src/finance_dashboard/backend/adapters/formats/trade_republic.py) as a template.

## Development

Install the app with the development tools and set up the commit hook:

```powershell
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\pre-commit install
```

- Run the tests: `.venv\Scripts\python -m pytest`
- Show all components of the design system: `.venv\Scripts\python -m finance_dashboard.frontend.gallery`

Code is formatted with [black](https://black.readthedocs.io), automatically on each commit. If black changes a file, the commit stops: stage the changes and commit again.

The requirements are in [Software_requirements.md](Software_requirements.md), the design system in [docs/design_system.md](docs/design_system.md), and the code structure and conventions in [CLAUDE.md](CLAUDE.md).

## License

[GNU General Public License v3.0](LICENSE)
