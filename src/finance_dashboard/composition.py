"""Composition root: the only place that chooses the implementations of the ports."""

import os
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QStandardPaths

from finance_dashboard.backend.adapters.storage.codecs import (
    AccountCodec,
    TransactionCodec,
)
from finance_dashboard.backend.adapters.storage.csv_repository import CsvRepository
from finance_dashboard.backend.application.ports import Repository
from finance_dashboard.backend.domain.accounts import Account
from finance_dashboard.backend.domain.transactions import Transaction

DATA_DIRECTORY_VARIABLE = "FINANCE_DASHBOARD_DATA"


@dataclass(frozen=True)
class Repositories:
    accounts: Repository[Account]
    transactions: Repository[Transaction]


def data_directory() -> Path:
    """Return the local app data folder of the user, or the folder set for trials."""
    if override := os.environ.get(DATA_DIRECTORY_VARIABLE):
        return Path(override)
    location = QStandardPaths.StandardLocation.GenericDataLocation
    return Path(QStandardPaths.writableLocation(location)) / "FinanceDashboard"


def create_repositories(directory: Path) -> Repositories:
    return Repositories(
        accounts=CsvRepository(directory / "accounts.csv", AccountCodec()),
        transactions=CsvRepository(directory / "transactions.csv", TransactionCodec()),
    )
