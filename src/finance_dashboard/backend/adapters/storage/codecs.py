"""Row codecs of all stored types. Dates are ISO dates, amounts use a decimal point."""

import re
from datetime import date
from decimal import Decimal

from finance_dashboard.backend.domain.accounts import Account
from finance_dashboard.backend.domain.statements import StatementTransaction
from finance_dashboard.backend.domain.transactions import Transaction

AMOUNT_PATTERN = re.compile(r"-?[0-9]+(\.[0-9]{1,2})?")


class AccountCodec:
    columns = ("id", "name", "iban")

    def to_row(self, item: Account) -> dict[str, str]:
        return {"id": item.id, "name": item.name, "iban": item.iban}

    def from_row(self, row: dict[str, str]) -> Account:
        return Account(id=row["id"], name=row["name"], iban=row["iban"])


class TransactionCodec:
    columns = (
        "id",
        "account_id",
        "booking_date",
        "value_date",
        "amount",
        "counterparty",
        "counterparty_iban",
        "purpose",
        "booking_text",
        "creditor_id",
    )

    def to_row(self, item: Transaction) -> dict[str, str]:
        details = item.details
        return {
            "id": item.id,
            "account_id": item.account_id,
            "booking_date": details.booking_date.isoformat(),
            "value_date": details.value_date.isoformat(),
            "amount": format(details.amount, "f"),
            "counterparty": details.counterparty,
            "counterparty_iban": details.counterparty_iban,
            "purpose": details.purpose,
            "booking_text": details.booking_text,
            "creditor_id": details.creditor_id,
        }

    def from_row(self, row: dict[str, str]) -> Transaction:
        return Transaction(
            id=row["id"],
            account_id=row["account_id"],
            details=StatementTransaction(
                booking_date=_parse_date(row, "booking_date"),
                value_date=_parse_date(row, "value_date"),
                amount=_parse_amount(row, "amount"),
                counterparty=row["counterparty"],
                counterparty_iban=row["counterparty_iban"],
                purpose=row["purpose"],
                booking_text=row["booking_text"],
                creditor_id=row["creditor_id"],
            ),
        )


def _parse_date(row: dict[str, str], column: str) -> date:
    try:
        return date.fromisoformat(row[column])
    except ValueError:
        raise ValueError(f"Ungültiges Datum in „{column}“: „{row[column]}“.") from None


def _parse_amount(row: dict[str, str], column: str) -> Decimal:
    if not AMOUNT_PATTERN.fullmatch(row[column]):
        raise ValueError(f"Ungültiger Betrag in „{column}“: „{row[column]}“.")
    return Decimal(row[column])
