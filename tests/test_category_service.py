import pytest
from fakes import InMemoryRepository

from finance_dashboard.backend.application.category_service import CategoryService
from finance_dashboard.backend.application.errors import InvalidInputError
from finance_dashboard.backend.application.ports import StorageError
from finance_dashboard.backend.application.settings import Settings
from finance_dashboard.backend.domain.categories import (
    Assignment,
    Category,
    category_tree,
)

HOME = Category("home", "Wohnen")
RENT = Category("rent", "Miete", "home")
LIVING = Category("living", "Lebenshaltung")


@pytest.fixture
def categories():
    return InMemoryRepository(HOME, RENT, LIVING)


@pytest.fixture
def assignments():
    return InMemoryRepository(
        Assignment("t1", "home", True),
        Assignment("t2", "rent", False),
        Assignment("t3", "living", True),
        Assignment("t4", "", True),
    )


@pytest.fixture
def service(categories, assignments):
    return CategoryService(categories, assignments, Settings(InMemoryRepository()))


def names(service):
    return [category.name for category in service.categories()]


def test_default_categories_do_not_return_after_deletion():
    service = CategoryService(
        InMemoryRepository(), InMemoryRepository(), Settings(InMemoryRepository())
    )
    service.create_defaults()
    assert names(service) == ["Wohnen", "Lebenshaltung", "Konsum", "Einkommen"]
    for category in service.categories():
        service.delete(category.id)
    service.create_defaults()
    assert names(service) == []


def test_interrupted_creation_of_defaults_can_be_repeated():
    settings = InMemoryRepository()
    service = CategoryService(
        InMemoryRepository(), InMemoryRepository(), Settings(settings)
    )
    settings.fails_to_save = True
    with pytest.raises(StorageError):
        service.create_defaults()
    settings.fails_to_save = False
    service.create_defaults()
    assert len(names(service)) == 4


def test_creates_main_category_and_subcategory(service):
    travel = service.create(" Reisen ")
    hotel = service.create("Hotel", travel.id)
    assert (travel.name, travel.parent_id) == ("Reisen", "")
    assert hotel.parent_id == travel.id


def test_rejects_subcategory_of_a_subcategory(service):
    with pytest.raises(InvalidInputError):
        service.create("Kaltmiete", "rent")


@pytest.mark.parametrize(("name", "parent_id"), [(" ", ""), ("WOHNEN", "")])
def test_rejects_invalid_name(service, name, parent_id):
    with pytest.raises(InvalidInputError):
        service.create(name, parent_id)


def test_same_name_is_allowed_in_different_categories(service):
    service.create("Miete", "living")
    service.create("Miete")


def test_renames_category(service):
    service.rename("home", "wohnen")
    assert names(service) == ["wohnen", "Miete", "Lebenshaltung"]
    with pytest.raises(InvalidInputError):
        service.rename("home", "Lebenshaltung")


def test_delete_makes_transactions_unassigned(service, assignments):
    service.delete("home")
    assert service.categories() == (LIVING,)
    assert [a.transaction_id for a in assignments.items] == ["t3", "t4"]


def test_interrupted_delete_leaves_no_assignment_to_a_missing_category(
    service, categories, assignments
):
    categories.fails_to_save = True
    with pytest.raises(StorageError):
        service.delete("home")
    assert [a.transaction_id for a in assignments.items] == ["t3", "t4"]


def test_tree_contains_every_category():
    orphan = Category("orphan", "Verwaist", "deleted")
    too_deep = Category("deep", "Zu tief", "rent")
    of_orphan = Category("child", "Kind", "orphan")
    tree = category_tree([RENT, HOME, orphan, too_deep, of_orphan])
    assert [(branch.main, branch.subcategories) for branch in tree] == [
        (HOME, (RENT,)),
        (orphan, ()),
        (too_deep, ()),
        (of_orphan, ()),
    ]
