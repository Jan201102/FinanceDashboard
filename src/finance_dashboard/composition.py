"""Composition root: the only place that chooses the implementations of the ports."""

import os
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QStandardPaths

from finance_dashboard.backend.adapters.categorizers import available_algorithms
from finance_dashboard.backend.adapters.formats import available_formats
from finance_dashboard.backend.adapters.storage.codecs import (
    AccountBalanceCodec,
    AccountCodec,
    AssignmentCodec,
    CategoryCodec,
    DeductionPartCodec,
    EnvelopeAccountCodec,
    EnvelopeCategoryCodec,
    EnvelopeCodec,
    ExpenseShareCodec,
    GroupCodec,
    PersonCodec,
    RefundPartCodec,
    RepaymentCodec,
    SettingCodec,
    SettlementDateCodec,
    TransactionCodec,
    TransferCorrectionCodec,
)
from finance_dashboard.backend.adapters.storage.csv_repository import CsvRepository
from finance_dashboard.backend.application.account_service import AccountService
from finance_dashboard.backend.application.analysis_service import AnalysisService
from finance_dashboard.backend.application.categorization_service import (
    CategorizationService,
)
from finance_dashboard.backend.application.category_service import CategoryService
from finance_dashboard.backend.application.deduction_service import DeductionService
from finance_dashboard.backend.application.envelope_service import EnvelopeService
from finance_dashboard.backend.application.import_service import ImportService
from finance_dashboard.backend.application.ledger_service import LedgerService
from finance_dashboard.backend.application.ports import Repository
from finance_dashboard.backend.application.refund_service import RefundService
from finance_dashboard.backend.application.services import Services
from finance_dashboard.backend.application.sharing_service import SharingService
from finance_dashboard.backend.application.settings import Setting, Settings
from finance_dashboard.backend.domain.accounts import Account, AccountBalance
from finance_dashboard.backend.domain.categories import Assignment, Category
from finance_dashboard.backend.domain.deductions import DeductionPart
from finance_dashboard.backend.domain.envelopes import (
    Envelope,
    EnvelopeAccount,
    EnvelopeCategory,
)
from finance_dashboard.backend.domain.refunds import RefundPart
from finance_dashboard.backend.domain.sharing import (
    ExpenseShare,
    Group,
    Person,
    Repayment,
)
from finance_dashboard.backend.domain.ledger import SettlementDate
from finance_dashboard.backend.domain.transactions import Transaction
from finance_dashboard.backend.domain.transfers import TransferCorrection

DATA_DIRECTORY_VARIABLE = "FINANCE_DASHBOARD_DATA"


@dataclass(frozen=True)
class Repositories:
    accounts: Repository[Account]
    balances: Repository[AccountBalance]
    transactions: Repository[Transaction]
    transfer_corrections: Repository[TransferCorrection]
    categories: Repository[Category]
    assignments: Repository[Assignment]
    settings: Repository[Setting]
    refunds: Repository[RefundPart]
    envelopes: Repository[Envelope]
    envelope_categories: Repository[EnvelopeCategory]
    envelope_accounts: Repository[EnvelopeAccount]
    groups: Repository[Group]
    people: Repository[Person]
    shares: Repository[ExpenseShare]
    repayments: Repository[Repayment]
    deductions: Repository[DeductionPart]
    settlement_dates: Repository[SettlementDate]


def data_directory() -> Path:
    """Return the local app data folder of the user, or the folder set for trials."""
    if override := os.environ.get(DATA_DIRECTORY_VARIABLE):
        return Path(override)
    location = QStandardPaths.StandardLocation.GenericDataLocation
    return Path(QStandardPaths.writableLocation(location)) / "FinanceDashboard"


def create_repositories(directory: Path) -> Repositories:
    return Repositories(
        accounts=CsvRepository(directory / "accounts.csv", AccountCodec()),
        balances=CsvRepository(directory / "balances.csv", AccountBalanceCodec()),
        transactions=CsvRepository(directory / "transactions.csv", TransactionCodec()),
        transfer_corrections=CsvRepository(
            directory / "transfer_corrections.csv", TransferCorrectionCodec()
        ),
        categories=CsvRepository(directory / "categories.csv", CategoryCodec()),
        assignments=CsvRepository(directory / "assignments.csv", AssignmentCodec()),
        settings=CsvRepository(directory / "settings.csv", SettingCodec()),
        refunds=CsvRepository(directory / "refunds.csv", RefundPartCodec()),
        envelopes=CsvRepository(directory / "envelopes.csv", EnvelopeCodec()),
        envelope_categories=CsvRepository(
            directory / "envelope_categories.csv", EnvelopeCategoryCodec()
        ),
        envelope_accounts=CsvRepository(
            directory / "envelope_accounts.csv", EnvelopeAccountCodec()
        ),
        groups=CsvRepository(directory / "groups.csv", GroupCodec()),
        people=CsvRepository(directory / "people.csv", PersonCodec()),
        shares=CsvRepository(directory / "expense_shares.csv", ExpenseShareCodec()),
        repayments=CsvRepository(directory / "repayments.csv", RepaymentCodec()),
        deductions=CsvRepository(directory / "deductions.csv", DeductionPartCodec()),
        settlement_dates=CsvRepository(
            directory / "settlement_dates.csv", SettlementDateCodec()
        ),
    )


def create_services(repositories: Repositories) -> Services:
    settings = Settings(repositories.settings)
    ledger = LedgerService(
        accounts=repositories.accounts,
        transactions=repositories.transactions,
        transfer_corrections=repositories.transfer_corrections,
        categories=repositories.categories,
        assignments=repositories.assignments,
        refunds=repositories.refunds,
        shares=repositories.shares,
        repayments=repositories.repayments,
        deductions=repositories.deductions,
        settlement_dates=repositories.settlement_dates,
    )
    categorization = CategorizationService(
        algorithms=available_algorithms(),
        ledger=ledger,
        categories=repositories.categories,
        assignments=repositories.assignments,
        settings=settings,
    )
    return Services(
        accounts=AccountService(
            accounts=repositories.accounts,
            balances=repositories.balances,
            transactions=repositories.transactions,
            links=[
                repositories.transfer_corrections,
                repositories.assignments,
                repositories.refunds,
                repositories.shares,
                repositories.repayments,
                repositories.deductions,
                repositories.settlement_dates,
            ],
        ),
        imports=ImportService(
            formats=available_formats(),
            accounts=repositories.accounts,
            balances=repositories.balances,
            transactions=repositories.transactions,
            categorize_unassigned=categorization.categorize_unassigned,
        ),
        ledger=ledger,
        categories=CategoryService(
            categories=repositories.categories,
            links=[repositories.assignments, repositories.envelope_categories],
            settings=settings,
        ),
        categorization=categorization,
        analysis=AnalysisService(ledger, repositories.categories),
        refunds=RefundService(ledger, repositories.refunds),
        deductions=DeductionService(ledger, repositories.deductions),
        envelopes=EnvelopeService(
            ledger=ledger,
            accounts=repositories.accounts,
            categories=repositories.categories,
            envelopes=repositories.envelopes,
            envelope_categories=repositories.envelope_categories,
            envelope_accounts=repositories.envelope_accounts,
        ),
        sharing=SharingService(
            ledger=ledger,
            groups=repositories.groups,
            people=repositories.people,
            shares=repositories.shares,
            repayments=repositories.repayments,
        ),
    )
