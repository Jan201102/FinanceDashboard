"""Texts and columns of the dialog that links a refund to its purchase."""

from finance_dashboard.backend.domain.refunds import PurchaseCandidate
from finance_dashboard.frontend.design.formatting import format_amount
from finance_dashboard.frontend.presenters.columns import Column
from finance_dashboard.frontend.presenters.formatting import format_date

CANDIDATE_COLUMNS: tuple[Column[PurchaseCandidate], ...] = (
    Column(
        "Buchungstag",
        lambda c: format_date(c.entry.transaction.details.booking_date),
        115,
        sort_key=lambda c: c.entry.transaction.details.booking_date,
    ),
    Column("Name", lambda c: c.entry.transaction.details.counterparty, 180),
    Column(
        "Verwendungszweck",
        lambda c: " ".join(c.entry.transaction.details.purpose.split()),
        240,
    ),
    Column(
        "Betrag",
        lambda c: format_amount(c.entry.transaction.details.amount),
        110,
        sort_key=lambda c: c.entry.transaction.details.amount,
        is_right_aligned=True,
    ),
    Column(
        "Noch offen",
        lambda c: format_amount(c.remaining),
        110,
        sort_key=lambda c: c.remaining,
        is_right_aligned=True,
    ),
)
