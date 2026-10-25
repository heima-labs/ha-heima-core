"""Staged Layer-2 keyword classification of Layer-0 active calendar windows."""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Literal
from unicodedata import normalize

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.payloads import freeze_house_fact_value
from ..contracts.timing import CalendarWindow


def _normalized(value: str) -> str:
    if type(value) is not str:
        raise TypeError("Calendar classifier text must be a primitive string")
    canonical_json_bytes(value)
    return " ".join(normalize("NFKC", value).casefold().split())


@dataclass(frozen=True, slots=True, init=False)
class KeywordClassifier:
    """Frozen vocabulary and priority; classification performs no I/O."""

    keywords: Mapping[str, tuple[str, ...]]
    priority_order: tuple[str, ...]
    _normalized_keywords: Mapping[str, tuple[str, ...]]

    def __init__(self) -> None:
        raise TypeError("Stage a keyword classifier before evaluation")

    def classify(self, texts: tuple[str, ...]) -> str | None:
        if type(texts) is not tuple:
            raise TypeError("Keyword classifier needs a finite tuple of texts")
        normalized_texts = tuple(_normalized(text) for text in texts)
        for category in self.priority_order:
            if any(
                keyword in text
                for text in normalized_texts
                for keyword in self._normalized_keywords[category]
            ):
                return category
        return None


def stage_keyword_classifier(
    keywords: dict[str, list[str]], priority_order: list[str]
) -> KeywordClassifier:
    """Reject malformed or ambiguous vocabulary before a generation activates."""
    if type(keywords) is not dict or type(priority_order) is not list:
        raise TypeError("Calendar classifier configuration needs dictionary and list")
    if not keywords:
        raise ValueError("Calendar classifier needs a nonempty category set")
    if any(type(category) is not str for category in priority_order):
        raise TypeError("Calendar priority categories must be primitive strings")
    if len(priority_order) != len(keywords) or len(set(priority_order)) != len(priority_order):
        raise ValueError("Calendar priority must list every category exactly once")
    if set(priority_order) != set(keywords):
        raise ValueError("Calendar priority has missing or extra categories")
    frozen: dict[str, tuple[str, ...]] = {}
    normalized: dict[str, tuple[str, ...]] = {}
    for category, words in keywords.items():
        if type(category) is not str:
            raise TypeError("Calendar category must be a primitive string")
        freeze_house_fact_value(category)
        if type(words) is not list or not words:
            raise ValueError("Calendar category needs a nonempty keyword list")
        normalized_words = tuple(_normalized(word) for word in words)
        if any(not word for word in normalized_words):
            raise ValueError("Calendar keyword must be nonempty after normalization")
        frozen[category] = tuple(words)
        normalized[category] = normalized_words
    canonical_json_bytes(priority_order)
    result = object.__new__(KeywordClassifier)
    object.__setattr__(result, "keywords", MappingProxyType(frozen))
    object.__setattr__(result, "priority_order", tuple(priority_order))
    object.__setattr__(result, "_normalized_keywords", MappingProxyType(normalized))
    return result


@dataclass(frozen=True, slots=True)
class CalendarReadResult:
    available: bool
    value: str | None
    diagnostic: Literal["invalid_calendar_input"] | None


@dataclass(frozen=True, slots=True, init=False)
class CalendarInterpretation:
    classifier: KeywordClassifier

    def __init__(self) -> None:
        raise TypeError("Stage a calendar interpretation before evaluation")

    def decode(self, active_windows: object) -> CalendarReadResult:
        if type(active_windows) is not tuple or any(
            type(window) is not CalendarWindow for window in active_windows
        ):
            return CalendarReadResult(False, None, "invalid_calendar_input")
        summaries = tuple(window.summary for window in active_windows)
        try:
            category = self.classifier.classify(summaries)
        except TypeError, ValueError:
            return CalendarReadResult(False, None, "invalid_calendar_input")
        return CalendarReadResult(category is not None, category, None)


def stage_calendar_interpretation(classifier: KeywordClassifier) -> CalendarInterpretation:
    if type(classifier) is not KeywordClassifier:
        raise TypeError("Calendar interpretation needs a staged classifier")
    result = object.__new__(CalendarInterpretation)
    object.__setattr__(result, "classifier", classifier)
    return result
