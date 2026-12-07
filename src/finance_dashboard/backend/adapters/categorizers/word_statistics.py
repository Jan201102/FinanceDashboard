"""Compares the words of a transaction with those of each category (naive Bayes).

Card payments name the shop only in the purpose, so all texts are used. Wrong categories
are not corrected automatically (ALG-4), so a category is only suggested if it is
 - probable enough compared with the other categories, and
 - a better explanation than a category without examples. Otherwise, a payment in an
   unknown shop would get the most frequent category because of words like "Karte".
"""

import math
import re
from collections import Counter, defaultdict
from collections.abc import Sequence
from dataclasses import dataclass

from finance_dashboard.backend.domain.transactions import (
    LabeledTransaction,
    Transaction,
)

WORD_PATTERN = re.compile(r"[^\W\d_]{3,}")
MIN_PROBABILITY = 0.9
# How likely a word without examples is in a known category, relative to a new one.
# Simulations with made-up data gave hardly any wrong suggestions with this value.
UNKNOWN_WORD_FACTOR = 0.2


@dataclass(frozen=True)
class WordScores:
    """Logarithmic frequency of a word in each category and in all examples."""

    by_category: list[float]
    overall: float


class WordStatistics:
    id = "word_statistics"
    name = "Wortstatistik"

    def train(self, examples: Sequence[LabeledTransaction]) -> "WordCategorizer":
        example_counts = Counter(example.category_id for example in examples)
        word_counts: dict[str, Counter[str]] = defaultdict(Counter)
        for example in examples:
            for word in _words(example.transaction):
                word_counts[word][example.category_id] += 1
        scores = {
            word: _word_scores(counts, example_counts)
            for word, counts in word_counts.items()
        }
        return WordCategorizer(example_counts, scores)


class WordCategorizer:
    def __init__(
        self, example_counts: Counter[str], scores: dict[str, WordScores]
    ) -> None:
        self._category_ids = list(example_counts)
        self._category_scores = [math.log(n) for n in example_counts.values()]
        self._scores = scores

    def suggest(self, transaction: Transaction) -> str | None:
        words = _words(transaction)
        known = [self._scores[word] for word in words if word in self._scores]
        # With a single category, there is nothing to compare.
        if not known or len(self._category_ids) < 2:
            return None

        word_totals = [math.fsum(s) for s in zip(*(word.by_category for word in known))]
        totals = list(map(sum, zip(word_totals, self._category_scores)))
        best = totals.index(max(totals))
        probability = 1 / math.fsum(math.exp(total - totals[best]) for total in totals)

        unknown_count = len(words) - len(known)
        known_category = word_totals[best] + unknown_count * math.log(
            UNKNOWN_WORD_FACTOR
        )
        new_category = math.fsum(word.overall for word in known)
        if probability < MIN_PROBABILITY or known_category <= new_category:
            return None
        return self._category_ids[best]


def _word_scores(counts: Counter[str], example_counts: Counter[str]) -> WordScores:
    """Return the scores of a word.

    Every category gets one additional example with the overall frequency of the word.
    A word that a category does not contain is then unlikely there, but not impossible.
    """
    overall = counts.total() / example_counts.total()
    return WordScores(
        by_category=[
            math.log((counts[category_id] + overall) / (example_count + 1))
            for category_id, example_count in example_counts.items()
        ],
        overall=math.log(overall),
    )


def _words(transaction: Transaction) -> set[str]:
    details = transaction.details
    text = f"{details.counterparty} {details.purpose} {details.booking_text}"
    return set(WORD_PATTERN.findall(text.casefold()))


ALGORITHM = WordStatistics()
