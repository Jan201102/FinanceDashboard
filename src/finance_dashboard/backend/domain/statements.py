"""Content of a bank export and the reasons for rejecting one."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal


@dataclass(frozen=True)
class StatementTransaction:
    """One transaction as exported by the bank. Expenses have a negative amount.

    Text fields are empty if the export does not contain them.
    """

    booking_date: date
    value_date: date
    amount: Decimal
    counterparty: str
    counterparty_iban: str
    purpose: str
    booking_text: str = ""
    creditor_id: str = ""


@dataclass(frozen=True)
class Balance:
    """Account balance after all transactions of the date known at the export."""

    amount: Decimal
    date: date


@dataclass(frozen=True)
class Statement:
    """Content of one export.

    The balance is None and the IBAN is empty if the export does not contain them.
    """

    transactions: tuple[StatementTransaction, ...]
    closing_balance: Balance | None
    account_iban: str = ""


@dataclass(frozen=True)
class StatementProblem:
    """Reason for rejecting a file, in German for display. Line is None for the file."""

    line: int | None
    reason: str


class InvalidStatementError(Exception):
    """The file does not match the format or contains invalid rows."""

    def __init__(self, problems: list[StatementProblem]) -> None:
        self.problems = tuple(problems)
        super().__init__(
            "; ".join(
                p.reason if p.line is None else f"Zeile {p.line}: {p.reason}"
                for p in problems
            )
        )
