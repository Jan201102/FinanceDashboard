"""Management of accounts (IMP-1)."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from uuid import uuid4

from finance_dashboard.backend.application.errors import InvalidInputError
from finance_dashboard.backend.application.ports import Repository
from finance_dashboard.backend.domain.accounts import (
    Account,
    AccountBalance,
    current_balance,
    normalize_iban,
)
from finance_dashboard.backend.domain.statements import Balance
from finance_dashboard.backend.domain.transactions import Transaction, TransactionLink


@dataclass(frozen=True)
class AccountSummary:
    """An account with its current balance, which is None if unknown."""

    account: Account
    balance: Balance | None
    transaction_count: int


class AccountService:
    """The links are all repositories whose items refer to transactions."""

    def __init__(
        self,
        accounts: Repository[Account],
        balances: Repository[AccountBalance],
        transactions: Repository[Transaction],
        links: Sequence[Repository[TransactionLink]],
    ) -> None:
        self._accounts = accounts
        self._balances = balances
        self._transactions = transactions
        self._links = tuple(links)

    def accounts(self) -> tuple[Account, ...]:
        return self._accounts.load()

    def summaries(self) -> list[AccountSummary]:
        known_balances = {b.account_id: b.balance for b in self._balances.load()}
        transactions = self._transactions.load()
        summaries = []
        for account in self._accounts.load():
            own = [t for t in transactions if t.account_id == account.id]
            known = known_balances.get(account.id)
            balance = None if known is None else current_balance(known, own)
            summaries.append(AccountSummary(account, balance, len(own)))
        return summaries

    def create(self, name: str, iban: str = "") -> Account:
        accounts = self._accounts.load()
        account = _validated(Account(uuid4().hex, name, iban), accounts)
        self._accounts.save([*accounts, account])
        return account

    def update(self, account_id: str, name: str, iban: str) -> None:
        accounts = self._accounts.load()
        others = [account for account in accounts if account.id != account_id]
        changed = _validated(Account(account_id, name, iban), others)
        self._accounts.save(changed if a.id == account_id else a for a in accounts)

    def delete(self, account_id: str) -> None:
        """Delete the account, its transactions and everything linked to them."""
        transactions = self._transactions.load()
        deleted_ids = {t.id for t in transactions if t.account_id == account_id}
        balances = self._balances.load()
        accounts = self._accounts.load()

        # Links go first, so an interruption never leaves links without a target.
        for repository in self._links:
            links = repository.load()
            repository.save(
                link for link in links if deleted_ids.isdisjoint(link.transaction_ids)
            )
        self._transactions.save(t for t in transactions if t.id not in deleted_ids)
        self._balances.save(b for b in balances if b.account_id != account_id)
        self._accounts.save(a for a in accounts if a.id != account_id)


def _validated(account: Account, others: Iterable[Account]) -> Account:
    """Return the account with cleaned values or raise InvalidInputError."""
    account = replace(
        account, name=account.name.strip(), iban=normalize_iban(account.iban)
    )
    if not account.name:
        raise InvalidInputError("Gib einen Namen für das Konto ein.")
    for other in others:
        if other.name.casefold() == account.name.casefold():
            raise InvalidInputError(f"Ein Konto „{other.name}“ gibt es bereits.")
        if account.iban and normalize_iban(other.iban) == account.iban:
            raise InvalidInputError(
                f"Diese IBAN gehört zum Konto „{other.name}“.", field="iban"
            )
    return account
