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
    color_slot: int | None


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


def color_slots(categories: Iterable[Category]) -> dict[str, int | None]:
    """Return the color slot by category ID. Subcategories share that of their main.

    None, which is shown as unassigned, only occurs before the colors are prepared.
    """
    slots = {}
    for branch in category_tree(categories):
        for category in (branch.main, *branch.subcategories):
            slots[category.id] = branch.main.color_slot
    return slots


def category_choices(categories: Iterable[Category]) -> list[CategoryChoice]:
    """Return all categories in the displayed order, subcategories after their main."""
    categories = list(categories)
    slots = color_slots(categories)
    choices = []
    for branch in sorted_tree(categories):
        main = branch.main
        slot = slots[main.id]
        choices.append(CategoryChoice(main.id, main.name, main.name, False, slot))
        for sub in branch.subcategories:
            full_name = f"{main.name} › {sub.name}"
            choices.append(CategoryChoice(sub.id, sub.name, full_name, True, slot))
    return choices


def delete_question(category: Category) -> str:
    return f"Kategorie „{category.name}“ löschen?"


def delete_consequence(subcategory_count: int) -> str:
    text = "Die Umsätze bleiben erhalten, sind danach aber nicht mehr zugeordnet."
    if subcategory_count == 0:
        return text
    subcategories = (
        "Die Unterkategorie wird"
        if subcategory_count == 1
        else f"Die {subcategory_count} Unterkategorien werden"
    )
    return f"{subcategories} ebenfalls gelöscht. {text}"
