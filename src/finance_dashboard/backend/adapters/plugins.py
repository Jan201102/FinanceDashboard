"""Discovery of interchangeable implementations."""

import pkgutil
from importlib import import_module
from types import ModuleType
from typing import Any


def load_plugins(package: ModuleType, attribute: str) -> list[Any]:
    """Return the given attribute of every module in the package, sorted by name."""
    plugins = [
        getattr(import_module(f"{package.__name__}.{module.name}"), attribute)
        for module in pkgutil.iter_modules(package.__path__)
    ]
    return sorted(plugins, key=lambda plugin: plugin.name)
