"""All use cases that the user interface can call."""

from dataclasses import dataclass

from finance_dashboard.backend.application.account_service import AccountService
from finance_dashboard.backend.application.import_service import ImportService
from finance_dashboard.backend.application.ledger_service import LedgerService


@dataclass(frozen=True)
class Services:
    accounts: AccountService
    imports: ImportService
    ledger: LedgerService
