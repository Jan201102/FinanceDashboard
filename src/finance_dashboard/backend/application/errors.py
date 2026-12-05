"""Errors that the user can resolve."""


class InvalidInputError(Exception):
    """The user entered something invalid. The message is in German for display."""


class InvalidIbanError(InvalidInputError):
    """The IBAN of an account cannot be used."""
