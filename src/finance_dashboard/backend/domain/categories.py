"""Categories and their assignment to transactions."""

from collections.abc import Iterable
from dataclasses import dataclass, replace
from typing import Protocol

DEFAULT_CATEGORY_NAMES = ("Wohnen", "Lebenshaltung", "Konsum", "Einkommen")
# Number of category colors in the design system. A test checks that both agree.
CATEGORY_COLOR_COUNT = 8


@dataclass(frozen=True)
class Category:
    """A main category, or a subcategory if it has a parent. There is one sublevel.

    A main category keeps its color, so it looks the same in every view and every time.
    Subcategories have none and use the color of their main category.
    """

    id: str
    name: str
    parent_id: str = ""
    color_slot: int | None = None


class CategoryLink(Protocol):
    """Data of the user that refers to a category and is deleted with it."""

    @property
    def category_id(self) -> str: ...


@dataclass(frozen=True)
class Assignment:
    """Category of a transaction, set by the user or by an algorithm.

    An empty category ID means that the user wants the transaction to be unassigned.
    """

    transaction_id: str
    category_id: str
    is_manual: bool

    @property
    def transaction_ids(self) -> tuple[str, ...]:
        return (self.transaction_id,)


@dataclass(frozen=True)
class CategoryBranch:
    main: Category
    subcategories: tuple[Category, ...]


def category_tree(categories: Iterable[Category]) -> list[CategoryBranch]:
    """Group subcategories by main category.

    A category whose parent is not a main category is treated as one itself, so that
    none disappears.
    """
    categories = list(categories)
    main_ids = {category.id for category in categories if not category.parent_id}
    return [
        CategoryBranch(
            main,
            tuple(
                sub
                for sub in categories
                if main.id in main_ids and sub.parent_id == main.id
            ),
        )
        for main in categories
        if main.parent_id not in main_ids
    ]


def with_colors(categories: Iterable[Category]) -> list[Category]:
    """Give every main category without a color the least used one, the first on ties."""
    result = list(categories)
    usage = [0] * CATEGORY_COLOR_COUNT
    for category in result:
        if category.color_slot is not None and not category.parent_id:
            usage[category.color_slot] += 1
    for position, category in enumerate(result):
        if category.color_slot is None and not category.parent_id:
            slot = usage.index(min(usage))
            usage[slot] += 1
            result[position] = replace(category, color_slot=slot)
    return result
