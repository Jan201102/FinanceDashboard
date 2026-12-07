"""Charts of spending (ANA-6).

To add a chart, add a module to this package that defines CHART, a class whose
instances implement SpendingChart. It is found automatically and offered beside the
others. Each view gets its own instances, so a chart can keep settings of its view.
"""

import pkgutil
from collections.abc import Callable
from importlib import import_module
from typing import Protocol

from PySide6.QtWidgets import QWidget

from finance_dashboard.frontend.presenters.analysis import Share

ClickHandler = Callable[[str | None, str | None], None]
"""Receives the key of a share and, for a click on one of its parts, the part's
category ID, else None."""


class SpendingChart(Protocol):
    name: str
    """Name shown to the user."""

    def create(self, shares: list[Share], on_click: ClickHandler) -> QWidget:
        """Draw the positive shares. A click on one calls on_click(key, None), a
        click on one of its parts on_click(key, category ID of the part)."""
        ...


# Shown first, because the requirements ask for it (ANA-3).
FIRST_MODULE = "pie"


def available_charts() -> list[SpendingChart]:
    """Return new instances of all charts, the pie chart first."""
    names = sorted(
        (module.name for module in pkgutil.iter_modules(__path__)),
        key=lambda name: (name != FIRST_MODULE, name),
    )
    modules = [import_module(f"{__name__}.{name}") for name in names]
    # Modules without a chart, e.g. shared helpers, are skipped.
    return [module.CHART() for module in modules if hasattr(module, "CHART")]
