import re

from .extraction import DETECTORS, clean_value
from .models import FieldSuggestion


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
