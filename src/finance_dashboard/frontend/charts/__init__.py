"""Charts of spending (ANA-6).

To add a chart, add a module to this package that defines CHART, an object implementing
SpendingChart. It is found automatically and offered beside the others.
"""

import pkgutil
from collections.abc import Callable
from importlib import import_module
from typing import Protocol

from PySide6.QtWidgets import QWidget

from finance_dashboard.frontend.presenters.analysis import Share


class SpendingChart(Protocol):
    name: str
    """Name shown to the user."""

    def create(
        self, shares: list[Share], on_click: Callable[[str | None], None]
    ) -> QWidget:
        """Draw the positive shares. A click on one passes its key to on_click."""
        ...


# Shown first, because the requirements ask for it (ANA-3).
FIRST_MODULE = "pie"


def available_charts() -> list[SpendingChart]:
    """Return all charts, the pie chart first."""
    names = sorted(
        (module.name for module in pkgutil.iter_modules(__path__)),
        key=lambda name: (name != FIRST_MODULE, name),
    )
    modules = [import_module(f"{__name__}.{name}") for name in names]
    # Modules without a chart, e.g. shared helpers, are skipped.
    return [module.CHART for module in modules if hasattr(module, "CHART")]
