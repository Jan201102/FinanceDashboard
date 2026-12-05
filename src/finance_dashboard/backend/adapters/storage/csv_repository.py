"""Repository that keeps all items of one type in a CSV file."""

import csv
import os
from collections.abc import Iterable, Mapping
from contextlib import suppress
from pathlib import Path
from typing import Protocol

from finance_dashboard.backend.application.ports import StorageError

DELIMITER = ";"


class RowCodec[T](Protocol):
    """Converts between an item and the cells of its row."""

    columns: tuple[str, ...]
    added_columns: Mapping[str, str]
    """Columns that older files lack, with the value they get there."""

    def to_row(self, item: T) -> dict[str, str]: ...

    def from_row(self, row: dict[str, str]) -> T:
        """Return the item or raise ValueError with a German message."""
        ...


class CsvRepository[T]:
    """Implements Repository. A missing file means that there are no items."""

    def __init__(self, path: Path, codec: RowCodec[T]) -> None:
        self._path = path
        self._codec = codec

    def load(self) -> tuple[T, ...]:
        try:
            # utf-8-sig also accepts the byte order mark that Excel adds.
            with self._path.open(encoding="utf-8-sig", newline="") as file:
                return self._read_items(file)
        except FileNotFoundError:
            return ()
        except UnicodeDecodeError:
            raise self._error("Die Datei ist nicht in UTF-8 kodiert.") from None
        except OSError as error:
            raise self._error("Die Datei kann nicht gelesen werden.") from error

    def save(self, items: Iterable[T]) -> None:
        try:
            self._replace_file(items)
        except OSError as error:
            raise self._error("Die Datei kann nicht gespeichert werden.") from error

    def _replace_file(self, items: Iterable[T]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        # The name ends in .csv so that git ignores it like the data itself.
        temporary_path = self._path.with_suffix(".tmp.csv")
        try:
            self._write_file(temporary_path, items)
            os.replace(temporary_path, self._path)
        except BaseException:
            with suppress(OSError):
                temporary_path.unlink(missing_ok=True)
            raise

    def _write_file(self, path: Path, items: Iterable[T]) -> None:
        with path.open("w", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, self._codec.columns, delimiter=DELIMITER)
            writer.writeheader()
            writer.writerows(self._codec.to_row(item) for item in items)
            file.flush()
            os.fsync(file.fileno())

    def _read_items(self, lines: Iterable[str]) -> tuple[T, ...]:
        reader = csv.reader(lines, delimiter=DELIMITER, strict=True)
        columns = self._codec.columns
        added = self._codec.added_columns
        items = []
        line = 1
        try:
            header = tuple(next(reader, ()))
            if header not in (columns, tuple(c for c in columns if c not in added)):
                raise ValueError(f"Erwartete Spalten: {DELIMITER.join(columns)}")
            line = reader.line_num + 1
            for cells in reader:
                if cells:
                    if len(cells) != len(header):
                        raise ValueError(
                            f"{len(header)} Spalten erwartet, {len(cells)} gefunden."
                        )
                    row = {**added, **dict(zip(header, cells))}
                    items.append(self._codec.from_row(row))
                line = reader.line_num + 1
        except UnicodeDecodeError:
            raise  # A ValueError, but it concerns the whole file.
        except csv.Error:
            raise self._error("Die Zeile ist kein gültiges CSV.", line) from None
        except ValueError as error:
            raise self._error(str(error), line) from error
        return tuple(items)

    def _error(self, reason: str, line: int | None = None) -> StorageError:
        position = "" if line is None else f", Zeile {line}"
        return StorageError(f"{self._path}{position}: {reason}")
