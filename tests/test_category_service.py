import pytest
from fakes import InMemoryRepository

from finance_dashboard.backend.application.category_service import CategoryService
from finance_dashboard.backend.application.errors import InvalidInputError
from finance_dashboard.backend.application.ports import StorageError
from finance_dashboard.backend.application.settings import Setting, Settings
from finance_dashboard.backend.domain.categories import (
    CATEGORY_COLOR_COUNT,
    Assignment,
    Category,
    category_tree,
    with_colors,
)
from finance_dashboard.backend.domain.envelopes import EnvelopeCategory
from finance_dashboard.frontend.design.tokens import DARK, LIGHT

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
def envelope_links():
    return InMemoryRepository(
        EnvelopeCategory("rent-envelope", "rent"),
        EnvelopeCategory("living-envelope", "living"),
    )


@pytest.fixture
def service(categories, assignments, envelope_links):
    # The default categories were created before, so that prepare() keeps them away.
    settings = Settings(InMemoryRepository(Setting("default_categories_created", "1")))
    return CategoryService(categories, [assignments, envelope_links], settings)


def names(service):
    return [category.name for category in service.categories()]


def test_default_categories_do_not_return_after_deletion():
    service = CategoryService(
        InMemoryRepository(), [InMemoryRepository()], Settings(InMemoryRepository())
    )
    service.prepare()
    assert names(service) == ["Wohnen", "Lebenshaltung", "Konsum", "Einkommen"]
    for category in service.categories():
        service.delete(category.id)
    service.prepare()
    assert names(service) == []


def test_interrupted_creation_of_defaults_can_be_repeated():
    settings = InMemoryRepository()
    service = CategoryService(
        InMemoryRepository(), [InMemoryRepository()], Settings(settings)
    )
    settings.fails_to_save = True
    with pytest.raises(StorageError):
        service.prepare()
    settings.fails_to_save = False
    service.prepare()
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


def test_delete_removes_the_category_from_its_envelope(service, envelope_links):
    service.delete("home")
    assert envelope_links.items == (EnvelopeCategory("living-envelope", "living"),)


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


def test_new_main_category_gets_the_least_used_color(service, categories):
    service.prepare()
    slots = {c.id: c.color_slot for c in categories.items}
    assert slots == {"home": 0, "rent": None, "living": 1}
    travel = service.create("Reisen")
    hotel = service.create("Hotel", travel.id)
    assert (travel.color_slot, hotel.color_slot) == (2, None)


def test_colors_stay_when_a_category_is_deleted(service, categories):
    service.prepare()
    service.create("Reisen")
    service.delete("living")
    service.prepare()
    assert [c.color_slot for c in categories.items] == [0, None, 2]
    assert service.create("Auto").color_slot == 1


def test_colors_repeat_after_all_are_used():
    many = [Category(str(i), str(i)) for i in range(CATEGORY_COLOR_COUNT + 1)]
    assert [c.color_slot for c in with_colors(many)][-2:] == [7, 0]


def test_domain_knows_the_number_of_design_colors():
    assert CATEGORY_COLOR_COUNT == len(LIGHT.categories) == len(DARK.categories)
