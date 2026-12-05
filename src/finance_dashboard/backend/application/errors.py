"""Errors that the user can resolve."""


class InvalidInputError(Exception):
    """The user entered something invalid. The message is in German for display.

    The field names the input that is wrong, if it is one of several.
    """

    def __init__(self, message: str, field: str = "") -> None:
        super().__init__(message)
        self.field = field
