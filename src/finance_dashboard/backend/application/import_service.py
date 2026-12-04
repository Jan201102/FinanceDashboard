"""Import of bank exports into an account."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from datetime import date
from uuid import uuid4

from finance_dashboard.backend.application.errors import InvalidInputError
from finance_dashboard.backend.application.ports import Repository, StatementFormat
from finance_dashboard.backend.domain.accounts import (
    Account,
    AccountBalance,
    current_balance,
    normalize_iban,
)
from finance_dashboard.backend.domain.statements import (
    Balance,
    InvalidStatementError,
    Statement,
    StatementProblem,
    StatementTransaction,
)
from finance_dashboard.backend.domain.transactions import Transaction, find_duplicates


@dataclass(frozen=True)
class PreviewRow:
    details: StatementTransaction
    is_duplicate: bool


@dataclass(frozen=True)
class ImportPreview:
    """What an import would do.

    The suggested balance is the expected one after the import, or None if unknown.
    """

    account_id: str
    statement: Statement
    rows: tuple[PreviewRow, ...]
    suggested_balance: Balance | None

    @property
    def needs_balance(self) -> bool:
        """Whether the user has to enter the balance (IMP-6)."""
        return bool(self.rows) and self.statement.closing_balance is None


class ImportService:
    def __init__(
        self,
        formats: Sequence[StatementFormat],
        accounts: Repository[Account],
        balances: Repository[AccountBalance],
        transactions: Repository[Transaction],
        categorize_unassigned: Callable[[], None],
    ) -> None:
        self.formats = tuple(formats)
        self._accounts = accounts
        self._balances = balances
        self._transactions = transactions
        self._categorize_unassigned = categorize_unassigned

    def preview(
        self, content: bytes, statement_format: StatementFormat, account_id: str
    ) -> ImportPreview:
        """Parse a file without saving anything, or raise InvalidStatementError."""
        statement = statement_format.parse(content)
        _check_account(statement, account_id, self._accounts.load())
        existing = self._transactions_of(account_id)
        rows = _preview_rows(existing, statement)
        new = _new_transactions(rows, account_id)
        known = self._known_balance(account_id)
        return ImportPreview(
            account_id=account_id,
            statement=statement,
            rows=rows,
            suggested_balance=known and current_balance(known, [*existing, *new]),
        )

    def commit(self, preview: ImportPreview, entered_balance: Balance | None) -> int:
        """Save the new transactions and return their number.

        The entered balance is required if the preview needs one, and ignored otherwise.
        """
        if preview.needs_balance and entered_balance is None:
            raise InvalidInputError("Bitte geben Sie den Kontostand ein.")

        account_id = preview.account_id
        statement = preview.statement
        accounts = self._accounts.load()
        _check_account(statement, account_id, accounts)
        # Compared again, so committing a preview twice adds nothing.
        existing = self._transactions_of(account_id)
        rows = _preview_rows(existing, statement)
        new = _new_transactions(rows, account_id)

        self._save_iban(accounts, account_id, statement.account_iban)
        # The balance is valid without the transactions up to its date. Saving it first
        # means that an interrupted import can simply be repeated.
        if preview.needs_balance:
            self._save_balance(account_id, entered_balance, replaces_same_date=True)
        elif closing := statement.closing_balance:
            self._save_balance(
                account_id, closing, replaces_same_date=_is_later_export(existing, new)
            )
        if new:
            self._transactions.save([*self._transactions.load(), *new])
        # Also without new transactions, to complete an import that was interrupted here.
        self._categorize_unassigned()
        return len(new)

    def _transactions_of(self, account_id: str) -> list[Transaction]:
        return [t for t in self._transactions.load() if t.account_id == account_id]

    def _known_balance(self, account_id: str) -> Balance | None:
        return next(
            (b.balance for b in self._balances.load() if b.account_id == account_id),
            None,
        )

    def _save_iban(
        self, accounts: Sequence[Account], account_id: str, iban: str
    ) -> None:
        if iban and not _find_account(accounts, account_id).iban:
            iban = normalize_iban(iban)
            self._accounts.save(
                replace(a, iban=iban) if a.id == account_id else a for a in accounts
            )

    def _save_balance(
        self, account_id: str, balance: Balance, replaces_same_date: bool
    ) -> None:
        """Keep only the newest balance."""
        known = self._known_balance(account_id)
        if known is not None and (
            balance.date < known.date
            or (balance.date == known.date and not replaces_same_date)
        ):
            return
        others = [b for b in self._balances.load() if b.account_id != account_id]
        self._balances.save([*others, AccountBalance(account_id, balance)])


def _check_account(
    statement: Statement, account_id: str, accounts: Sequence[Account]
) -> None:
    """Raise InvalidStatementError if the file belongs to another account."""
    target = _find_account(accounts, account_id)
    iban = normalize_iban(statement.account_iban)
    if not iban:
        return
    owner = next((a for a in accounts if normalize_iban(a.iban) == iban), None)
    if owner is not None and owner.id != account_id:
        reason = f"Die Datei gehört zum Konto „{owner.name}“."
    elif owner is None and target.iban:
        reason = f"Die Datei gehört zur IBAN {iban}, nicht zum Konto „{target.name}“."
    else:
        return
    raise InvalidStatementError([StatementProblem(None, reason)])


def _is_later_export(
    existing: Sequence[Transaction], new: Sequence[Transaction]
) -> bool:
    """Return whether an export is later than another one with the same closing date.

    It is if it has new bookings in the known period. New bookings before that period
    only mean that the export starts earlier.
    """
    start = min((t.details.booking_date for t in existing), default=date.min)
    return any(t.details.booking_date >= start for t in new)


def _find_account(accounts: Sequence[Account], account_id: str) -> Account:
    for account in accounts:
        if account.id == account_id:
            return account
    raise InvalidInputError("Das Konto gibt es nicht mehr.")


def _preview_rows(
    existing: Sequence[Transaction], statement: Statement
) -> tuple[PreviewRow, ...]:
    duplicates = find_duplicates(
        [transaction.details for transaction in existing], statement.transactions
    )
    return tuple(map(PreviewRow, statement.transactions, duplicates))


def _new_transactions(rows: Sequence[PreviewRow], account_id: str) -> list[Transaction]:
    return [
        Transaction(uuid4().hex, account_id, row.details)
        for row in rows
        if not row.is_duplicate
    ]
