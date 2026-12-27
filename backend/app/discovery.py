import re
from collections import Counter

from .extraction import DETECTORS, clean_value
from .models import FieldSuggestion, KeywordSuggestion

STOPWORDS = {
    "le", "la", "les", "un", "une", "des", "du", "de", "et", "ou", "à", "au", "aux",
    "en", "dans", "pour", "par", "sur", "sous", "avec", "sans", "ce", "cet", "cette",
    "ces", "est", "sont", "être", "avoir", "a", "il", "elle", "ils", "elles", "nous",
    "vous", "je", "tu", "son", "sa", "ses", "notre", "votre", "leurs", "mon", "ma",
    "mes", "the", "a", "an", "and", "or", "of", "for", "to", "in", "on", "with",
    "this", "that", "these", "those", "is", "are", "was", "were", "be", "been",
    "please", "veui", "voici", "ci", "jointe", "joint", "bonjour", "merci",
}

WORD_RE = re.compile(r"[A-Za-zÀ-ÿ0-9]+")


def _candidates(text: str) -> set[str]:
    words = [w.lower() for w in WORD_RE.findall(text)]
    found: set[str] = set()
    for n in (1, 2, 3):
        for i in range(len(words) - n + 1):
            gram = words[i : i + n]
            first, last = gram[0], gram[-1]
            if len(first) < 3 or len(last) < 3:
                continue
            if first in STOPWORDS or last in STOPWORDS:
                continue
            if not any(char.isalpha() for char in gram[0]) or not any(
                char.isalpha() for char in gram[-1]
            ):
                continue
            found.add(" ".join(gram))
    return found


def suggest_keywords(texts: list[str], limit: int = 10) -> list[KeywordSuggestion]:
    occurrences: Counter[str] = Counter()
    for text in texts:
        for candidate in _candidates(text):
            occurrences[candidate] += 1
    total = len(texts)
    ranked = sorted(
        occurrences.items(),
        key=lambda item: (-item[1], -len(item[0].split()), item[0]),
    )
    return [
        KeywordSuggestion(
            keyword=keyword, occurrences=count, total_samples=total
        )
        for keyword, count in ranked[:limit]
    ]


def suggest_fields(texts: list[str]) -> list[FieldSuggestion]:
    suggestions = []
    total = len(texts)
    for key, detector in DETECTORS.items():
        examples: list[str] = []
        occurrences = 0
        for text in texts:
            matches: list[str] = []
            for match in re.finditer(detector["pattern"], text):
                group = match.group(1) if match.lastindex else match.group(0)
                value = clean_value(key, group)
                if value and value not in matches:
                    matches.append(value)
            if matches:
                occurrences += 1
                for value in matches:
                    if value not in examples and len(examples) < 3:
                        examples.append(value)
        if occurrences:
            suggestions.append(
                FieldSuggestion(
                    key=key,
                    label=detector["label"],
                    pattern=detector["pattern"],
                    examples=examples,
                    occurrences=occurrences,
                    total_samples=total,
                )
            )
    return suggestions
