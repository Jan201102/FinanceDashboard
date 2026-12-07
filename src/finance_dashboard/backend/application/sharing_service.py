"""Groups, shared expenses and repayments (GRP)."""

from collections.abc import Callable, Collection, Iterable, Mapping
from dataclasses import dataclass, replace
from decimal import Decimal
from uuid import uuid4

from finance_dashboard.backend.application.errors import InvalidInputError
from finance_dashboard.backend.application.ledger_service import LedgerService, Links
from finance_dashboard.backend.application.ports import Repository
from finance_dashboard.backend.domain.ledger import EntryKind
from finance_dashboard.backend.domain.refunds import RefundPart
from finance_dashboard.backend.domain.sharing import (
    CENT,
    SELF,
    Debt,
    ExpenseShare,
    Group,
    Person,
    Repayment,
    debts,
    split_equally,
    total_by_person,
)

SELF_NAME = "Ich"


@dataclass(frozen=True)
class GroupDetails:
    group: Group
    people: tuple[Person, ...]


@dataclass(frozen=True)
class GroupLinks:
    """Everything that links transactions to one group, without deleted ones."""

    shares: tuple[ExpenseShare, ...]
    refunds: tuple[RefundPart, ...]
    """The refund parts of the shared purchases, which reduce the shares (GRP-5)."""
    repayments: tuple[Repayment, ...]

    def transaction_ids(self) -> set[str]:
        return (
            {share.transaction_id for share in self.shares}
            | {part.refund_id for part in self.refunds}
            | {repayment.transaction_id for repayment in self.repayments}
        )


class SharingService:
    def __init__(
        self,
        ledger: LedgerService,
        groups: Repository[Group],
        people: Repository[Person],
        shares: Repository[ExpenseShare],
        repayments: Repository[Repayment],
    ) -> None:
        self._ledger = ledger
        self._groups = groups
        self._people = people
        self._shares = shares
        self._repayments = repayments

    # Groups and people (GRP-1)

    def groups(self) -> list[GroupDetails]:
        people = self._people.load()
        return [
            GroupDetails(group, tuple(p for p in people if p.group_id == group.id))
            for group in self._groups.load()
        ]

    def create_group(self, name: str) -> Group:
        groups = self._groups.load()
        group = Group(uuid4().hex, _clean_name(name, "die Gruppe"))
        _check_unique(group.name, [g.name for g in groups], "Die Gruppe")
        self._groups.save([*groups, group])
        return group

    def rename_group(self, group_id: str, name: str) -> None:
        groups = self._groups.load()
        name = _clean_name(name, "die Gruppe")
        _check_unique(name, [g.name for g in groups if g.id != group_id], "Die Gruppe")
        self._groups.save(
            replace(g, name=name) if g.id == group_id else g for g in groups
        )

    def delete_group(self, group_id: str) -> None:
        """Delete a group and its people, if nothing is shared with it."""
        if self._is_used(lambda link: link.group_id == group_id):
            raise InvalidInputError(
                "Die Gruppe hat geteilte Ausgaben oder Rückzahlungen. Löse sie zuerst."
            )
        # Links and people go first, so an interruption leaves nothing that refers
        # to a deleted group.
        self._remove_stale_links(lambda link: link.group_id == group_id)
        self._people.save(p for p in self._people.load() if p.group_id != group_id)
        self._groups.save(g for g in self._groups.load() if g.id != group_id)

    def add_person(self, group_id: str, name: str) -> Person:
        if all(group.id != group_id for group in self._groups.load()):
            raise InvalidInputError("Die Gruppe gibt es nicht mehr.")
        people = self._people.load()
        person = Person(uuid4().hex, group_id, _clean_name(name, "die Person"))
        _check_person_name(person, people)
        self._people.save([*people, person])
        return person

    def rename_person(self, person_id: str, name: str) -> None:
        people = self._people.load()
        person = replace(
            _find_person(people, person_id), name=_clean_name(name, "die Person")
        )
        _check_person_name(person, people)
        self._people.save(person if p.id == person_id else p for p in people)

    def delete_person(self, person_id: str) -> None:
        """Delete a person, if nothing is shared with them."""
        if self._is_used(lambda link: link.person_id == person_id):
            raise InvalidInputError(
                "Die Person hat Anteile oder Rückzahlungen. Löse sie zuerst."
            )
        self._remove_stale_links(lambda link: link.person_id == person_id)
        self._people.save(p for p in self._people.load() if p.id != person_id)

    # Shared expenses (GRP-2, GRP-3)

    def shares_of(self, transaction_id: str) -> list[ExpenseShare]:
        return [s for s in self._shares.load() if s.transaction_id == transaction_id]

    def share(
        self,
        transaction_id: str,
        group_id: str,
        person_ids: Collection[str],
        amounts: Mapping[str, Decimal] | None = None,
    ) -> None:
        """Share an outgoing payment, equally or by the given amounts per person.

        The person ID of the user is sharing.SELF. Raise InvalidInputError with the
        field people or amounts.
        """
        entry = self._ledger.entry(transaction_id)
        if entry.kind is not EntryKind.EXPENSE:
            raise InvalidInputError(
                "Nur Ausgaben, die keine Umbuchung sind, können geteilt werden."
            )
        person_ids = list(dict.fromkeys(person_ids))
        self._check_members(group_id, person_ids)
        total = -entry.transaction.details.amount
        parts = (
            dict(zip(person_ids, split_equally(total, len(person_ids))))
            if amounts is None
            else {id_: amounts.get(id_, Decimal(0)) for id_ in person_ids}
        )
        _check_amounts(parts, total)
        others = [s for s in self._shares.load() if s.transaction_id != transaction_id]
        new = [
            ExpenseShare(transaction_id, group_id, person_id, amount)
            for person_id, amount in parts.items()
        ]
        self._shares.save([*others, *new])

    def _check_members(self, group_id: str, person_ids: Collection[str]) -> None:
        if all(group.id != group_id for group in self._groups.load()):
            raise InvalidInputError("Die Gruppe gibt es nicht mehr.", field="people")
        members = {p.id for p in self._people.load() if p.group_id == group_id}
        if not person_ids:
            raise InvalidInputError("Wähle mindestens eine Person.", field="people")
        if any(id_ != SELF and id_ not in members for id_ in person_ids):
            raise InvalidInputError(
                "Eine der Personen gehört nicht zur Gruppe.", field="people"
            )

    def unshare(self, transaction_id: str) -> None:
        self._shares.save(
            s for s in self._shares.load() if s.transaction_id != transaction_id
        )

    # Repayments (GRP-4)

    def repay(self, transaction_id: str, group_id: str, person_id: str) -> None:
        """Count an incoming payment as repayment of a person in a group."""
        entry = self._ledger.entry(transaction_id)
        if entry.kind is EntryKind.TRANSFER:
            raise InvalidInputError(
                "Diese Zahlung ist eine Umbuchung. Markiere sie zuerst mit „Keine "
                "Umbuchung“, wenn sie eine Rückzahlung ist."
            )
        if entry.kind not in (EntryKind.INCOME, EntryKind.REPAYMENT):
            raise InvalidInputError("Eine Rückzahlung muss eine Einnahme sein.")
        if entry.has_deductions:
            raise InvalidInputError(
                "Diese Einnahme verringert ein Abzug. Löse zuerst den Abzug, wenn sie "
                "eine Rückzahlung ist."
            )
        person = _find_person(self._people.load(), person_id)
        if person.group_id != group_id:
            raise InvalidInputError("Die Person gehört nicht zur Gruppe.")
        others = [
            r for r in self._repayments.load() if r.transaction_id != transaction_id
        ]
        self._repayments.save([*others, Repayment(transaction_id, group_id, person_id)])

    def repayment_of(self, transaction_id: str) -> Repayment | None:
        repayments = self._repayments.load()
        return next((r for r in repayments if r.transaction_id == transaction_id), None)

    def unrepay(self, transaction_id: str) -> None:
        self._repayments.save(
            r for r in self._repayments.load() if r.transaction_id != transaction_id
        )

    # Debts (GRP-5)

    def debts(self, group_id: str) -> list[Debt]:
        """Return what each person of the group still owes the user."""
        links = self._ledger.links()
        group = self._group_links(links, group_id)
        parts = links.refund_parts()
        refunded = total_by_person(
            parts[(r.refund_id, r.purchase_id)] for r in group.refunds
        )
        repaid = total_by_person(
            {r.person_id: links.details[r.transaction_id].amount}
            for r in group.repayments
        )
        people = [p for p in self._people.load() if p.group_id == group_id]
        return debts(people, group.shares, refunded, repaid)

    def transaction_ids(self, group_id: str) -> set[str]:
        """Return the IDs of the transactions that make up the debts of the group:
        its shared expenses, their refunds and the repayments."""
        return self._group_links(self._ledger.links(), group_id).transaction_ids()

    def _group_links(self, links: Links, group_id: str) -> GroupLinks:
        shares = tuple(
            s
            for s in self._shares.load()
            if s.group_id == group_id and s.transaction_id in links.details
        )
        purchase_ids = {share.transaction_id for share in shares}
        return GroupLinks(
            shares,
            tuple(r for r in links.refunds if r.purchase_id in purchase_ids),
            tuple(r for r in links.repayments if r.group_id == group_id),
        )

    def _remove_stale_links(
        self, matches: Callable[[ExpenseShare | Repayment], bool]
    ) -> None:
        """Remove links to deleted transactions, which _is_used ignores."""
        self._shares.save(s for s in self._shares.load() if not matches(s))
        self._repayments.save(r for r in self._repayments.load() if not matches(r))

    def _is_used(self, matches: Callable[[ExpenseShare | Repayment], bool]) -> bool:
        """Links to deleted transactions are ignored, as everywhere."""
        existing = self._ledger.links().details
        links = [*self._shares.load(), *self._repayments.load()]
        return any(matches(link) for link in links if link.transaction_id in existing)


def _clean_name(name: str, what: str) -> str:
    name = name.strip()
    if not name:
        raise InvalidInputError(f"Gib einen Namen für {what} ein.")
    return name


def _check_unique(name: str, others: Iterable[str], what: str) -> None:
    for other in others:
        if other.casefold() == name.casefold():
            raise InvalidInputError(f"{what} „{other}“ gibt es bereits.")


def _check_person_name(person: Person, people: Iterable[Person]) -> None:
    if person.name.casefold() == SELF_NAME.casefold():
        raise InvalidInputError(f"„{SELF_NAME}“ steht schon für dich.")
    _check_unique(
        person.name,
        [p.name for p in people if p.group_id == person.group_id and p.id != person.id],
        "Die Person",
    )


def _check_amounts(parts: Mapping[str, Decimal], total: Decimal) -> None:
    """The shares must add up to the full amount (GRP-3)."""
    for amount in parts.values():
        if amount < 0 or amount != amount.quantize(CENT):
            raise InvalidInputError(
                "Gib jeden Anteil als Betrag ab 0 in ganzen Cent an.", field="amounts"
            )
    if sum(parts.values(), Decimal(0)) != total:
        raise InvalidInputError(
            "Die Anteile ergeben zusammen nicht den ganzen Betrag.", field="amounts"
        )


def _find_person(people: Iterable[Person], person_id: str) -> Person:
    for person in people:
        if person.id == person_id:
            return person
    raise InvalidInputError("Die Person gibt es nicht mehr.")
