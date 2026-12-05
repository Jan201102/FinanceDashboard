"""Helpers for bank formats that are CSV files, by default German ones with semicolons."""

import csv
import io
import re
from collections.abc import Callable
from datetime import date, datetime
from decimal import Decimal

from finance_dashboard.backend.domain.statements import (
    InvalidStatementError,
    StatementProblem,
)

AMOUNT_PATTERN = re.compile(r"-?(\d{1,3}(\.\d{3})+|\d+),\d{2}")

Row = dict[str, str]


def parse_table[T](
    content: bytes,
    encoding: str,
    columns: list[str],
    format_name: str,
    parse_row: Callable[[Row], T],
    delimiter: str = ";",
) -> list[T]:
    """Parse every non-empty row below the column header.

    Lines above the header are skipped. parse_row reports an invalid row by raising
    ValueError with a German message. All invalid rows are reported together.
    """
    rows = _read_rows(content, encoding, delimiter)
    header_index = next(
        (i for i, (_, cells) in enumerate(rows) if cells == columns), None
    )
    if header_index is None:
        raise InvalidStatementError(
            [StatementProblem(None, f"Die Datei hat nicht das Format „{format_name}“.")]
        )

    parsed = []
    problems = []
    for line, cells in rows[header_index + 1 :]:
        try:
            if len(cells) != len(columns):
                raise ValueError(
                    f"{len(columns)} Spalten erwartet, {len(cells)} gefunden."
                )
            parsed.append(parse_row(dict(zip(columns, cells))))
        except ValueError as error:
            problems.append(StatementProblem(line, str(error)))
    if problems:
        raise InvalidStatementError(problems)
    return parsed


def parse_date(row: Row, column: str) -> date:
    try:
        return datetime.strptime(row[column], "%d.%m.%Y").date()
    except ValueError:
        raise ValueError(f"Ungültiges Datum in „{column}“: „{row[column]}“.") from None


def parse_amount(row: Row, column: str) -> Decimal:
    """Parse an amount such as -1.234,56."""
    if not AMOUNT_PATTERN.fullmatch(row[column]):
        raise ValueError(f"Ungültiger Betrag in „{column}“: „{row[column]}“.")
    return Decimal(row[column].replace(".", "").replace(",", "."))


def require_euro(row: Row, column: str) -> None:
    if row[column] != "EUR":
        raise ValueError(f"Nur EUR wird unterstützt, nicht „{row[column]}“.")


def _read_rows(
    content: bytes, encoding: str, delimiter: str
) -> list[tuple[int, list[str]]]:
    """Return the non-empty rows with the line each one starts on."""
    try:
        text = content.decode(encoding)
    except UnicodeDecodeError:
        raise InvalidStatementError(
            [StatementProblem(None, "Die Zeichenkodierung der Datei ist ungültig.")]
        ) from None

    reader = csv.reader(io.StringIO(text, newline=""), delimiter=delimiter, strict=True)
    rows = []
    start_line = 1
    try:
        for cells in reader:
            cells = [cell.strip() for cell in cells]
            if any(cells):
                rows.append((start_line, cells))
            start_line = reader.line_num + 1
    except csv.Error:
        raise InvalidStatementError(
            [StatementProblem(start_line, "Die Zeile ist kein gültiges CSV.")]
        ) from None
    return rows
