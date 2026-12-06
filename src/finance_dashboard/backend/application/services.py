"""All use cases that the user interface can call."""

from dataclasses import dataclass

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
from finance_dashboard.backend.application.refund_service import RefundService
from finance_dashboard.backend.application.sharing_service import SharingService


@dataclass(frozen=True)
class Services:
    accounts: AccountService
    imports: ImportService
    ledger: LedgerService
    categories: CategoryService
    categorization: CategorizationService
    analysis: AnalysisService
    refunds: RefundService
    deductions: DeductionService
    envelopes: EnvelopeService
    sharing: SharingService
