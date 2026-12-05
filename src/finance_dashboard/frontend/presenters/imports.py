"""Loading and describing the preview of an import (IMP-2)."""

from dataclasses import dataclass
from pathlib import Path

from finance_dashboard.backend.application.errors import InvalidInputError
from finance_dashboard.backend.application.import_service import (
    ImportPreview,
    ImportService,
    PreviewRow,
)
from finance_dashboard.backend.application.ports import StatementFormat, StorageError
from finance_dashboard.backend.domain.statements import (
    InvalidStatementError,
    StatementProblem,
)
from finance_dashboard.frontend.design.formatting import format_amount
from finance_dashboard.frontend.presenters.columns import Column
from finance_dashboard.frontend.presenters.formatting import (
    format_date,
    format_transaction_count,
)

PREVIEW_COLUMNS: tuple[Column[PreviewRow], ...] = (
    Column(
        "Status", lambda row: "bereits vorhanden" if row.is_duplicate else "neu", 130
    ),
    Column("Buchungstag", lambda row: format_date(row.details.booking_date), 100),
    Column("Name", lambda row: row.details.counterparty, 180),
    Column("Verwendungszweck", lambda row: " ".join(row.details.purpose.split()), 280),
    Column(
        "Betrag",
        lambda row: format_amount(row.details.amount, show_plus=True),
        110,
        is_right_aligned=True,
    ),
)

PROBLEM_COLUMNS: tuple[Column[StatementProblem], ...] = (
    Column(
        "Zeile",
        lambda problem: "" if problem.line is None else str(problem.line),
        70,
        is_right_aligned=True,
    ),
    Column("Grund", lambda problem: problem.reason, 650),
)


@dataclass(frozen=True)
class PreviewResult:
    """Either a preview or the reasons why the file cannot be imported."""

    preview: ImportPreview | None = None
    problems: tuple[StatementProblem, ...] = ()

    @property
    def summary(self) -> str:
        if self.preview is None:
            return "Die Datei kann nicht importiert werden."
        duplicate_count = sum(row.is_duplicate for row in self.preview.rows)
        new_count = len(self.preview.rows) - duplicate_count
        return (
            f"Neu: {format_transaction_count(new_count)}. "
            f"Bereits vorhanden: {format_transaction_count(duplicate_count)}."
        )


def load_preview(
    service: ImportService,
    path: Path,
    statement_format: StatementFormat,
    account_id: str,
) -> PreviewResult:
    try:
        content = path.read_bytes()
        return PreviewResult(service.preview(content, statement_format, account_id))
    except InvalidStatementError as error:
        return PreviewResult(problems=error.problems)
    except OSError:
        reason = "Die Datei kann nicht gelesen werden."
    except (InvalidInputError, StorageError) as error:
        reason = str(error)
    return PreviewResult(problems=(StatementProblem(None, reason),))
