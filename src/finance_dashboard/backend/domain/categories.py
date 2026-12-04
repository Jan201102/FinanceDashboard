"""Categories and their assignment to transactions."""

from collections.abc import Iterable
from dataclasses import dataclass

DEFAULT_CATEGORY_NAMES = ("Wohnen", "Lebenshaltung", "Konsum", "Einkommen")


@dataclass(frozen=True)
class Category:
    """A main category, or a subcategory if it has a parent. There is one sublevel."""

    id: str
    name: str
    parent_id: str = ""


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
