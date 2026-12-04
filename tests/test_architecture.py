"""Checks the Dependency Rule: imports between layers point inward only."""

import ast
from pathlib import Path

import pytest

import finance_dashboard

ROOT = Path(finance_dashboard.__file__).parent
PACKAGE = "finance_dashboard"
DOMAIN = f"{PACKAGE}.backend.domain"
APPLICATION = f"{PACKAGE}.backend.application"
ADAPTERS = f"{PACKAGE}.backend.adapters"
FRONTEND = f"{PACKAGE}.frontend"
ALLOWED_LAYERS = {
    DOMAIN: {DOMAIN},
    APPLICATION: {DOMAIN, APPLICATION},
    ADAPTERS: {DOMAIN, APPLICATION, ADAPTERS},
    FRONTEND: {DOMAIN, APPLICATION, FRONTEND},
}
# Other modules the inner layers may use. Never add one that does I/O.
INNER_LAYER_MODULES = {
    "collections",
    "dataclasses",
    "datetime",
    "decimal",
    "enum",
    "typing",
    "uuid",
}
COMPOSITION_FILES = {"__main__.py", "composition.py"}
PACKAGE_FILES = {"__init__.py", "backend/__init__.py"}


def layer_directory(layer):
    return ROOT.joinpath(*layer.split(".")[1:])


def imported_names(source):
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            yield from (alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, "Use absolute imports."
            yield from (f"{node.module}.{alias.name}" for alias in node.names)


def is_inside(name, package):
    return name == package or name.startswith(f"{package}.")


def violations(layer, source):
    for name in imported_names(source):
        top_level = name.split(".")[0]
        if top_level == PACKAGE:
            if not any(is_inside(name, allowed) for allowed in ALLOWED_LAYERS[layer]):
                yield name
        elif layer in (DOMAIN, APPLICATION):
            if top_level not in INNER_LAYER_MODULES:
                yield name
        elif layer == ADAPTERS and top_level == "PySide6":
            yield name


@pytest.mark.parametrize("layer", ALLOWED_LAYERS)
def test_layer_imports_only_allowed_modules(layer):
    files = list(layer_directory(layer).rglob("*.py"))
    assert files
    found = {
        str(file.relative_to(ROOT)): names
        for file in files
        if (names := list(violations(layer, file.read_text("utf-8"))))
    }
    assert found == {}


@pytest.mark.parametrize(
    ("layer", "source"),
    [
        (DOMAIN, "from finance_dashboard.backend.application import ports"),
        (DOMAIN, "import PySide6.QtCore"),
        (DOMAIN, "import sqlite3"),
        (APPLICATION, "from pathlib import Path"),
        (APPLICATION, "from finance_dashboard.backend import adapters"),
        (ADAPTERS, "from PySide6 import QtCore"),
        (FRONTEND, "import finance_dashboard.backend.adapters.formats"),
        (FRONTEND, "from finance_dashboard import composition"),
    ],
)
def test_violation_is_found(layer, source):
    assert list(violations(layer, source))


def test_every_file_belongs_to_a_layer_or_the_composition_root():
    directories = [layer_directory(layer) for layer in ALLOWED_LAYERS]
    others = {
        file.relative_to(ROOT).as_posix()
        for file in ROOT.rglob("*.py")
        if not any(file.is_relative_to(directory) for directory in directories)
    }
    assert others == COMPOSITION_FILES | PACKAGE_FILES


@pytest.mark.parametrize("file", sorted(PACKAGE_FILES))
def test_package_file_imports_nothing(file):
    assert list(imported_names((ROOT / file).read_text("utf-8"))) == []


def test_presenters_do_not_use_qt():
    for file in (ROOT / "frontend" / "presenters").rglob("*.py"):
        names = imported_names(file.read_text("utf-8"))
        assert not [name for name in names if is_inside(name, "PySide6")], file
