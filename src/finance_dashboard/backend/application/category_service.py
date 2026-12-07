"""Management of categories (CAT-1 to CAT-3)."""

from collections.abc import Iterable, Sequence
from dataclasses import replace
from uuid import uuid4

from finance_dashboard.backend.application.errors import InvalidInputError
from finance_dashboard.backend.application.ports import Repository
from finance_dashboard.backend.application.settings import Settings
from finance_dashboard.backend.domain.categories import (
    DEFAULT_CATEGORY_NAMES,
    Category,
    CategoryLink,
    with_colors,
)

DEFAULTS_CREATED = "default_categories_created"


class CategoryService:
    """The links are all repositories whose items refer to categories."""

    def __init__(
        self,
        categories: Repository[Category],
        links: Sequence[Repository[CategoryLink]],
        settings: Settings,
    ) -> None:
        self._categories = categories
        self._links = tuple(links)
        self._settings = settings

    def categories(self) -> tuple[Category, ...]:
        return self._categories.load()

    def prepare(self) -> None:
        """Create the default categories once (CAT-2) and give each category a color.

        Categories from before colors were stored get them here.
        """
        if not self._settings.get(DEFAULTS_CREATED):
            self._create_defaults()
        categories = self._categories.load()
        colored = with_colors(categories)
        if colored != list(categories):
            self._categories.save(colored)

    def _create_defaults(self) -> None:
        categories = self._categories.load()
        # Some can exist already if the first attempt was interrupted.
        existing_names = {category.name for category in categories}
        missing = [
            Category(uuid4().hex, name)
            for name in DEFAULT_CATEGORY_NAMES
            if name not in existing_names
        ]
        self._categories.save([*categories, *missing])
        self._settings.set(DEFAULTS_CREATED, "true")

    def create(self, name: str, parent_id: str = "") -> Category:
        """Create a main category, or a subcategory if a main category is given."""
        categories = self._categories.load()
        if parent_id and _find(categories, parent_id).parent_id:
            raise InvalidInputError("Eine Unterkategorie kann nicht unterteilt werden.")
        category = _validated(Category(uuid4().hex, name, parent_id), categories)
        *_, category = with_colors([*categories, category])
        self._categories.save([*categories, category])
        return category

    def rename(self, category_id: str, name: str) -> None:
        categories = self._categories.load()
        category = replace(_find(categories, category_id), name=name)
        renamed = _validated(category, categories)
        self._categories.save(renamed if c.id == category_id else c for c in categories)

    def delete(self, category_id: str) -> None:
        """Delete the category and its subcategories. Their transactions stay."""
        categories = self._categories.load()
        deleted_ids = {c.id for c in categories if category_id in (c.id, c.parent_id)}
        # Links go first, so an interruption never leaves links without a target.
        for repository in self._links:
            links = repository.load()
            repository.save(
                link for link in links if link.category_id not in deleted_ids
            )
        self._categories.save(c for c in categories if c.id not in deleted_ids)


def _find(categories: Iterable[Category], category_id: str) -> Category:
    for category in categories:
        if category.id == category_id:
            return category
    raise InvalidInputError("Die Kategorie gibt es nicht mehr.")


def _validated(category: Category, categories: Iterable[Category]) -> Category:
    """Return the category with a clean name or raise InvalidInputError."""
    category = replace(category, name=category.name.strip())
    if not category.name:
        raise InvalidInputError("Gib einen Namen für die Kategorie ein.")
    for other in categories:
        if (
            other.id != category.id
            and other.parent_id == category.parent_id
            and other.name.casefold() == category.name.casefold()
        ):
            raise InvalidInputError(f"Die Kategorie „{other.name}“ gibt es bereits.")
    return category
