"""Contract of all algorithms, followed by the behavior of each one."""

from dataclasses import replace

import pytest
from fakes import transaction

from finance_dashboard.backend.adapters.categorizers import (
    DEFAULT_ALGORITHM_ID,
    available_algorithms,
)
from finance_dashboard.backend.adapters.categorizers.known_counterparty import (
    KnownCounterparty,
)
from finance_dashboard.backend.adapters.categorizers.word_statistics import (
    WordStatistics,
)
from finance_dashboard.backend.domain.transactions import LabeledTransaction


def create(purpose="", counterparty="", iban="", creditor_id=""):
    base = transaction("t", iban=iban, purpose=purpose)
    details = replace(base.details, counterparty=counterparty, creditor_id=creditor_id)
    return replace(base, details=details)


def label(category_id, *values, **details):
    return LabeledTransaction(create(*values, **details), category_id)


EXAMPLES = [
    label("living", "Supermarkt Muster Berlin", "Kartenbank"),
    label("living", "Supermarkt Muster Berlin", "Kartenbank"),
    label("living", "Supermarkt Muster Hamburg", "Kartenbank"),
    label("home", "Miete Wohnung", "Hausverwaltung Beispiel", iban="DE00HOME"),
    label("home", "Miete Wohnung", "Hausverwaltung Beispiel", iban="DE00HOME"),
    label("fun", "Kino Beispiel Berlin", "Kartenbank"),
]


@pytest.fixture(params=available_algorithms(), ids=lambda algorithm: algorithm.id)
def algorithm(request):
    return request.param


def test_identifiers_are_unique_and_the_default_is_first():
    ids = [algorithm.id for algorithm in available_algorithms()]
    assert len(set(ids)) == len(ids)
    assert ids[0] == DEFAULT_ALGORITHM_ID


def test_is_not_sure_without_examples(algorithm):
    assert algorithm.train([]).suggest(EXAMPLES[0].transaction) is None


def test_is_not_sure_about_unknown_transaction(algorithm):
    categorizer = algorithm.train(EXAMPLES)
    unknown = create("Fahrrad Reparatur", "Werkstatt", iban="DE00NEW")
    assert categorizer.suggest(unknown) is None
    assert categorizer.suggest(create()) is None


def test_recognizes_repeated_payment(algorithm):
    assert algorithm.train(EXAMPLES).suggest(EXAMPLES[3].transaction) == "home"


def test_training_again_does_not_change_the_first_result(algorithm):
    first = algorithm.train(EXAMPLES)
    algorithm.train([])
    assert first.suggest(EXAMPLES[3].transaction) == "home"


def test_known_counterparty_needs_two_examples_that_agree():
    algorithm = KnownCounterparty()
    shop = create(counterparty="Laden")
    same = label("fun", counterparty="LADEN")
    assert algorithm.train([same]).suggest(shop) is None
    assert algorithm.train([same, same]).suggest(shop) == "fun"
    other = label("home", counterparty="Laden")
    assert algorithm.train([same, same, other]).suggest(shop) is None


def test_known_counterparty_prefers_the_most_specific_key():
    examples = [
        label("living", counterparty="Dienst", creditor_id="A"),
        label("living", counterparty="Dienst", creditor_id="A"),
        label("fun", counterparty="Dienst", creditor_id="B"),
    ]
    categorizer = KnownCounterparty().train(examples)
    assert categorizer.suggest(create(counterparty="Dienst", creditor_id="A")) == (
        "living"
    )
    assert categorizer.suggest(create(counterparty="Dienst")) is None


def test_word_statistics_finds_the_shop_in_the_purpose():
    shops = ["Kino", "Theater", "Museum", "Buchladen", "Konzert", "Zoo"]
    others = [label("fun", f"{shop} Berlin", "Kartenbank") for shop in shops]
    categorizer = WordStatistics().train(EXAMPLES + others)
    new_branch = create("Supermarkt Muster Bremen", "Kartenbank")
    assert categorizer.suggest(new_branch) == "living"


def test_word_statistics_is_not_sure_if_only_common_words_match():
    categorizer = WordStatistics().train(EXAMPLES)
    assert categorizer.suggest(create("Friseur Berlin", "Kartenbank")) is None


def test_word_statistics_does_not_prefer_frequent_categories():
    examples = [label("living", f"Laden{'abc'[i % 3]} Karte") for i in range(60)]
    examples += [label("fun", "Kino Karte"), label("fun", "Kino Karte")]
    assert WordStatistics().train(examples).suggest(create("Optiker Karte")) is None


def test_word_statistics_needs_two_categories():
    examples = [label("living", "Supermarkt Muster")] * 5
    assert WordStatistics().train(examples).suggest(examples[0].transaction) is None


def card(category_id, shop):
    return label(category_id, f"{shop}/BERLIN/DE Kartenverfügung", "Kartenbank AG")


def test_word_statistics_is_not_sure_about_other_shops_after_two_examples():
    examples = [card("living", "Supermarkt"), label("home", "Miete Wohnung")]
    categorizer = WordStatistics().train(examples)
    assert categorizer.suggest(card("", "Optiker").transaction) is None


def test_word_statistics_does_not_follow_a_single_contradicting_example():
    examples = [card("living", "Supermarkt")] * 10 + [card("fun", "Supermarkt")]
    examples += [card("living", f"Laden{letter}") for letter in "abcdefghij"] * 5
    examples += [label("home", "Miete Wohnung")] * 5
    suggested = WordStatistics().train(examples).suggest(examples[0].transaction)
    assert suggested != "fun"


def test_word_statistics_is_sure_despite_many_small_categories():
    examples = [card("living", "Backhaus")] * 20
    examples += [card("living", f"Laden{letter}") for letter in "abcdefghij"] * 18
    examples += [card(f"small-{c}", f"Geschäft{c}") for c in "abcdefghijklmnopqrst"]
    categorizer = WordStatistics().train(examples)
    assert categorizer.suggest(examples[0].transaction) == "living"
