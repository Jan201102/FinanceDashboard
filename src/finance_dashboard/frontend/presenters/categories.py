"""Names and order in which categories are shown."""

from collections.abc import Iterable
from dataclasses import dataclass

from finance_dashboard.backend.domain.categories import (
    Category,
    CategoryBranch,
    category_tree,
)
from finance_dashboard.frontend.presenters.formatting import text_sort_key

UNASSIGNED_NAME = "Nicht zugeordnet"


@dataclass(frozen=True)
class CategoryChoice:
    """The full name contains the main category, e.g. Wohnen › Miete."""

    id: str
    name: str
    full_name: str
    is_subcategory: bool


def sorted_tree(categories: Iterable[Category]) -> list[CategoryBranch]:
    """Return the category tree, sorted by name on both levels."""
    return sorted(
        (
            CategoryBranch(
                branch.main,
                tuple(
                    sorted(branch.subcategories, key=lambda c: text_sort_key(c.name))
                ),
            )
            for branch in category_tree(categories)
        ),
        key=lambda branch: text_sort_key(branch.main.name),
    )


def category_choices(categories: Iterable[Category]) -> list[CategoryChoice]:
    """Return all categories in the displayed order, subcategories after their main."""
    choices = []
    for branch in sorted_tree(categories):
        main = branch.main
        choices.append(CategoryChoice(main.id, main.name, main.name, False))
        for sub in branch.subcategories:
            full_name = f"{main.name} › {sub.name}"
            choices.append(CategoryChoice(sub.id, sub.name, full_name, True))
    return choices


def delete_question(category: Category, subcategory_count: int) -> str:
    subcategories = {0: "", 1: " mit 1 Unterkategorie"}.get(
        subcategory_count, f" mit {subcategory_count} Unterkategorien"
    )
    return (
        f"Kategorie „{category.name}“{subcategories} löschen?\n\n"
        "Die Umsätze bleiben erhalten, sind danach aber nicht mehr zugeordnet."
    )
