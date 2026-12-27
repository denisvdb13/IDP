import re

PATTERNS = {
    "numero": [
        r"(?i)\b(?:facture|invoice)\s*(?:n[°o]|num[ée]ro|number)?\s*[:\-#]?\s*([A-Z0-9][A-Z0-9\-/.]{2,})"
    ],
    "date": [r"\b(\d{2}/\d{2}/\d{4})\b", r"\b(\d{4}-\d{2}-\d{2})\b"],
    "montant_total": [
        r"(?i)total\s*(?:ttc)?\s*[:\-]?\s*([0-9][0-9\s.,]*)"
    ],
    "devise": [r"(€|EUR\b)"],
    "email": [r"[\w.-]+@[\w-]+\.[\w.]+"],
}


def _clean(field: str, value: str) -> str:
    value = value.strip().strip(".,;")
    if field == "montant_total":
        value = value.replace(" ", "").replace(",", ".")
    return value


def extract_fields(text: str) -> dict[str, str]:
    fields: dict[str, str] = {}
    for field, patterns in PATTERNS.items():
        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                group = match.group(1) if match.lastindex else match.group(0)
                fields[field] = _clean(field, group)
                break
    return fields
