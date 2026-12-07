"""Row codecs of all stored types. Dates are ISO dates, amounts use a decimal point."""

import re
from collections.abc import Mapping
from datetime import date
from decimal import Decimal

from finance_dashboard.backend.application.settings import Setting
from finance_dashboard.backend.domain.accounts import Account, AccountBalance
from finance_dashboard.backend.domain.categories import (
    CATEGORY_COLOR_COUNT,
    Assignment,
    Category,
)
from finance_dashboard.backend.domain.deductions import DeductionPart
from finance_dashboard.backend.domain.envelopes import (
    Envelope,
    EnvelopeAccount,
    EnvelopeCategory,
)
from finance_dashboard.backend.domain.ledger import SettlementDate
from finance_dashboard.backend.domain.refunds import RefundPart
from finance_dashboard.backend.domain.sharing import (
    ExpenseShare,
    Group,
    Person,
    Repayment,
)
from finance_dashboard.backend.domain.statements import Balance, StatementTransaction
from finance_dashboard.backend.domain.transactions import Transaction
from finance_dashboard.backend.domain.transfers import TransferCorrection

AMOUNT_PATTERN = re.compile(r"-?[0-9]+(\.[0-9]{1,2})?")


class Codec:
    """Base of the codecs whose files have not gained columns since the first version."""

    added_columns: Mapping[str, str] = {}


class AccountCodec(Codec):
    columns = ("id", "name", "iban")

    def to_row(self, item: Account) -> dict[str, str]:
        return {"id": item.id, "name": item.name, "iban": item.iban}

    def from_row(self, row: dict[str, str]) -> Account:
        return Account(id=row["id"], name=row["name"], iban=row["iban"])


class AccountBalanceCodec(Codec):
    columns = ("account_id", "date", "amount")

    def to_row(self, item: AccountBalance) -> dict[str, str]:
        return {
            "account_id": item.account_id,
            "date": item.balance.date.isoformat(),
            "amount": format(item.balance.amount, "f"),
        }

    def from_row(self, row: dict[str, str]) -> AccountBalance:
        balance = Balance(_parse_amount(row, "amount"), _parse_date(row, "date"))
        return AccountBalance(row["account_id"], balance)


class TransferCorrectionCodec(Codec):
    columns = ("transaction_id", "is_transfer")

    def to_row(self, item: TransferCorrection) -> dict[str, str]:
        return {
            "transaction_id": item.transaction_id,
            "is_transfer": _format_bool(item.is_transfer),
        }

    def from_row(self, row: dict[str, str]) -> TransferCorrection:
        return TransferCorrection(
            row["transaction_id"], _parse_bool(row, "is_transfer")
        )


class CategoryCodec(Codec):
    columns = ("id", "name", "parent_id", "color_slot")
    added_columns = {"color_slot": ""}

    def to_row(self, item: Category) -> dict[str, str]:
        return {
            "id": item.id,
            "name": item.name,
            "parent_id": item.parent_id,
            "color_slot": "" if item.color_slot is None else str(item.color_slot),
        }

    def from_row(self, row: dict[str, str]) -> Category:
        return Category(
            row["id"], row["name"], row["parent_id"], _parse_color_slot(row)
        )


class AssignmentCodec(Codec):
    columns = ("transaction_id", "category_id", "is_manual")

    def to_row(self, item: Assignment) -> dict[str, str]:
        return {
            "transaction_id": item.transaction_id,
            "category_id": item.category_id,
            "is_manual": _format_bool(item.is_manual),
        }

    def from_row(self, row: dict[str, str]) -> Assignment:
        is_manual = _parse_bool(row, "is_manual")
        return Assignment(row["transaction_id"], row["category_id"], is_manual)


class EnvelopeCodec(Codec):
    columns = ("id", "name", "budget")

    def to_row(self, item: Envelope) -> dict[str, str]:
        return {"id": item.id, "name": item.name, "budget": format(item.budget, "f")}

    def from_row(self, row: dict[str, str]) -> Envelope:
        return Envelope(row["id"], row["name"], _parse_amount(row, "budget"))


class EnvelopeCategoryCodec(Codec):
    columns = ("envelope_id", "category_id")

    def to_row(self, item: EnvelopeCategory) -> dict[str, str]:
        return {"envelope_id": item.envelope_id, "category_id": item.category_id}

    def from_row(self, row: dict[str, str]) -> EnvelopeCategory:
        return EnvelopeCategory(row["envelope_id"], row["category_id"])


class EnvelopeAccountCodec(Codec):
    columns = ("account_id",)

    def to_row(self, item: EnvelopeAccount) -> dict[str, str]:
        return {"account_id": item.account_id}

    def from_row(self, row: dict[str, str]) -> EnvelopeAccount:
        return EnvelopeAccount(row["account_id"])


class GroupCodec(Codec):
    columns = ("id", "name")

    def to_row(self, item: Group) -> dict[str, str]:
        return {"id": item.id, "name": item.name}

    def from_row(self, row: dict[str, str]) -> Group:
        return Group(row["id"], row["name"])


class PersonCodec(Codec):
    columns = ("id", "group_id", "name")

    def to_row(self, item: Person) -> dict[str, str]:
        return {"id": item.id, "group_id": item.group_id, "name": item.name}

    def from_row(self, row: dict[str, str]) -> Person:
        return Person(row["id"], row["group_id"], row["name"])


class ExpenseShareCodec(Codec):
    """The person ID is empty for the user."""

    columns = ("transaction_id", "group_id", "person_id", "amount")

    def to_row(self, item: ExpenseShare) -> dict[str, str]:
        return {
            "transaction_id": item.transaction_id,
            "group_id": item.group_id,
            "person_id": item.person_id,
            "amount": format(item.amount, "f"),
        }

    def from_row(self, row: dict[str, str]) -> ExpenseShare:
        return ExpenseShare(
            row["transaction_id"],
            row["group_id"],
            row["person_id"],
            _parse_amount(row, "amount"),
        )


class RepaymentCodec(Codec):
    columns = ("transaction_id", "group_id", "person_id")

    def to_row(self, item: Repayment) -> dict[str, str]:
        return {
            "transaction_id": item.transaction_id,
            "group_id": item.group_id,
            "person_id": item.person_id,
        }

    def from_row(self, row: dict[str, str]) -> Repayment:
        return Repayment(row["transaction_id"], row["group_id"], row["person_id"])


class DeductionPartCodec(Codec):
    columns = ("deduction_id", "income_id", "amount")

    def to_row(self, item: DeductionPart) -> dict[str, str]:
        return {
            "deduction_id": item.deduction_id,
            "income_id": item.income_id,
            "amount": format(item.amount, "f"),
        }

    def from_row(self, row: dict[str, str]) -> DeductionPart:
        return DeductionPart(
            row["deduction_id"], row["income_id"], _parse_amount(row, "amount")
        )


class RefundPartCodec(Codec):
    columns = ("refund_id", "purchase_id", "amount")
    # Before refunds could be split, each one belonged to one purchase as a whole.
    added_columns = {"amount": ""}

    def to_row(self, item: RefundPart) -> dict[str, str]:
        return {
            "refund_id": item.refund_id,
            "purchase_id": item.purchase_id,
            "amount": "" if item.amount is None else format(item.amount, "f"),
        }

    def from_row(self, row: dict[str, str]) -> RefundPart:
        amount = _parse_amount(row, "amount") if row["amount"] else None
        return RefundPart(row["refund_id"], row["purchase_id"], amount)


class SettlementDateCodec(Codec):
    columns = ("transaction_id", "date")

    def to_row(self, item: SettlementDate) -> dict[str, str]:
        return {"transaction_id": item.transaction_id, "date": item.day.isoformat()}

    def from_row(self, row: dict[str, str]) -> SettlementDate:
        return SettlementDate(row["transaction_id"], _parse_date(row, "date"))


class SettingCodec(Codec):
    columns = ("key", "value")

    def to_row(self, item: Setting) -> dict[str, str]:
        return {"key": item.key, "value": item.value}

    def from_row(self, row: dict[str, str]) -> Setting:
        return Setting(row["key"], row["value"])


class TransactionCodec(Codec):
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


def _format_bool(value: bool) -> str:
    return "true" if value else "false"


def _parse_bool(row: dict[str, str], column: str) -> bool:
    if row[column] not in ("true", "false"):
        raise ValueError(f"true oder false erwartet in „{column}“: „{row[column]}“.")
    return row[column] == "true"


def _parse_color_slot(row: dict[str, str]) -> int | None:
    text = row["color_slot"]
    if not text:
        return None
    if not text.isdigit() or int(text) >= CATEGORY_COLOR_COUNT:
        raise ValueError(f"Ungültige Farbe in „color_slot“: „{text}“.")
    return int(text)
