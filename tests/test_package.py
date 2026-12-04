import importlib

import pytest


@pytest.mark.parametrize("name", ["backend", "frontend"])
def test_subpackage_is_importable(name):
    importlib.import_module(f"finance_dashboard.{name}")
