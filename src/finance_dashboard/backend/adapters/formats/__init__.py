"""Bank formats.

To add a format, add a module to this package that defines FORMAT, an object
implementing StatementFormat. It is found automatically.
"""

import pkgutil
from importlib import import_module

from finance_dashboard.backend.application.ports import StatementFormat


def available_formats() -> list[StatementFormat]:
    """Return all bank formats, sorted by name."""
    formats = [
        import_module(f"{__name__}.{module.name}").FORMAT
        for module in pkgutil.iter_modules(__path__)
    ]
    return sorted(formats, key=lambda statement_format: statement_format.name)
