"""Texts and columns of groups, shares and debts."""

from collections.abc import Iterable, Mapping
from decimal import Decimal

from finance_dashboard.backend.domain.sharing import Debt
from finance_dashboard.frontend.design.formatting import format_amount
from finance_dashboard.frontend.presenters.columns import Column

DEBT_COLUMNS: tuple[Column[Debt], ...] = (
    Column("Person", lambda debt: debt.person.name, 180),
    Column(
        "Schuldet dir",
        lambda debt: format_amount(debt.open),
        130,
        sort_key=lambda debt: debt.open,
        is_right_aligned=True,
    ),
    Column(
        "Anteile",
        lambda debt: format_amount(debt.shares),
        120,
        sort_key=lambda debt: debt.shares,
        is_right_aligned=True,
    ),
    Column(
        "Erstattet",
        lambda debt: format_amount(debt.refunded),
        120,
        sort_key=lambda debt: debt.refunded,
        is_right_aligned=True,
    ),
    Column(
        "Zurückgezahlt",
        lambda debt: format_amount(debt.repaid),
        130,
        sort_key=lambda debt: debt.repaid,
        is_right_aligned=True,
    ),
)


def debt_summary(debts: Iterable[Debt]) -> str:
    """Debts and overpayments are added up separately, so they never cancel out."""
    debts = list(debts)
    owed = sum((debt.open for debt in debts if debt.open > 0), Decimal(0))
    overpaid = -sum((debt.open for debt in debts if debt.open < 0), Decimal(0))
    texts = []
    if owed:
        texts.append(f"Insgesamt schulden sie dir {format_amount(owed)}.")
    if overpaid:
        texts.append(f"Du hast {format_amount(overpaid)} zu viel zurückbekommen.")
    return " ".join(texts) or "Niemand schuldet dir etwas."


def share_sum_text(
    parts: Mapping[str, Decimal | None],
    total: Decimal,
    chosen: str = "jede gewählte Person",
) -> str:
    """Describe whether the entered parts add up to the full amount (GRP-3, ANA-5,
    ANA-8).

    Chosen names what the parts belong to, such as "jeden gewählten Kauf".
    """
    if any(amount is None for amount in parts.values()):
        return f"Gib für {chosen} einen Betrag wie 12,50 ein."
    entered = sum(parts.values(), Decimal(0))
    if entered == total:
        return f"Summe {format_amount(entered)}, das ist der ganze Betrag."
    rest = total - entered
    word = "fehlen" if rest > 0 else "sind zu viel"
    return f"Summe {format_amount(entered)}: {format_amount(abs(rest))} {word}."
