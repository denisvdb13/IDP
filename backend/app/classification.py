from .models import DocumentType

DEFAULT_LABEL = "non_classe"


def classify(text: str, types: list[DocumentType]) -> tuple[str, list[str]]:
    lowered = text.lower()
    best_id = DEFAULT_LABEL
    best_matches: list[str] = []
    for doc_type in types:
        matches = [kw for kw in doc_type.keywords if kw.lower() in lowered]
        if len(matches) > len(best_matches):
            best_id = doc_type.id
            best_matches = matches
    return best_id, best_matches
