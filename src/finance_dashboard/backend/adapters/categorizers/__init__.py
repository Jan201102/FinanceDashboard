"""Categorization algorithms.

To add an algorithm, add a module to this package that defines ALGORITHM, an object
implementing CategorizationAlgorithm. It is found automatically.
"""

import sys

from finance_dashboard.backend.adapters.plugins import load_plugins
from finance_dashboard.backend.application.ports import CategorizationAlgorithm

DEFAULT_ALGORITHM_ID = "word_statistics"


def available_algorithms() -> list[CategorizationAlgorithm]:
    """Return all algorithms, starting with the default one."""
    algorithms = load_plugins(sys.modules[__name__], "ALGORITHM")
    return sorted(algorithms, key=lambda a: a.id != DEFAULT_ALGORITHM_ID)
