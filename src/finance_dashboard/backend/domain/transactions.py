"""Imported transactions."""

from dataclasses import dataclass

from finance_dashboard.backend.domain.statements import StatementTransaction


@dataclass(frozen=True)
class Transaction:
    """A transaction of an account. The details are the imported data and never change.

    Everything the user adds, such as a category, refers to the ID (TRA-2).
    """

    id: str
    account_id: str
    details: StatementTransaction


@dataclass(frozen=True)
class LabeledTransaction:
    """A transaction with the category that the user set by hand."""

    transaction: Transaction
    category_id: str
