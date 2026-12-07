"""Bank formats.

To add a format, add a module to this package that defines FORMAT, an object
implementing StatementFormat. It is found automatically.
"""

import sys

from finance_dashboard.backend.adapters.plugins import load_plugins
from finance_dashboard.backend.application.ports import StatementFormat


def available_formats() -> list[StatementFormat]:
    """Return all bank formats, sorted by name."""
    return load_plugins(sys.modules[__name__], "FORMAT")
