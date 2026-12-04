"""Accounts of the user."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Account:
    """Any source of transactions. The IBAN is empty if unknown or not existing."""

    id: str
    name: str
    iban: str = ""
