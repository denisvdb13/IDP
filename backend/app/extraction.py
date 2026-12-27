import re

from .models import FieldConfig

DETECTORS = {
    "numero": {
        "label": "N° de document",
        "pattern": r"(?i)\b(?:facture|invoice)\s*(?:n[°o]|num[ée]ro|number)?\s*[:\-#]?\s*([A-Z0-9][A-Z0-9\-/.]{2,})",
    },
    "date": {
        "label": "Date",
        "pattern": r"\b(\d{2}/\d{2}/\d{4}|\d{4}-\d{2}-\d{2})\b",
    },
    "montant_total": {
        "label": "Montant total",
        "pattern": r"(?i)total\s*(?:ttc)?\s*[:\-]?\s*([0-9][0-9\s.,]*)",
    },
    "devise": {
        "label": "Devise",
        "pattern": r"(€|EUR\b)",
    },
    "email": {
        "label": "Email",
        "pattern": r"[\w.-]+@[\w-]+\.[\w.]+",
    },
    "telephone": {
        "label": "Téléphone",
        "pattern": r"\b((?:\+33|0)\s?\d(?:[\s.-]?\d{2}){4})\b",
    },
    "iban": {
        "label": "IBAN",
        "pattern": r"\b([A-Z]{2}\d{2}[A-Z0-9]{11,30})\b",
    },
    "siret": {
        "label": "SIRET",
        "pattern": r"\b(\d{3}\s?\d{3}\s?\d{3}\s?\d{5})\b",
    },
    "reference_commande": {
        "label": "N° de commande",
        "pattern": r"(?i)\b(?:commande|order)\s*(?:n[°o]|num[ée]ro)?\s*[:\-#]?\s*([A-Z0-9][A-Z0-9\-/]{2,})",
    },
}


def clean_value(field: str, value: str) -> str:
    value = value.strip().strip(".,;")
    if field == "montant_total":
        value = value.replace(" ", "").replace(",", ".")
    return value


def find_value(text: str, pattern: str) -> str | None:
    match = re.search(pattern, text)
    if not match:
        return None
    group = match.group(1) if match.lastindex else match.group(0)
    return group


def find_all_values(text: str, pattern: str) -> list[str]:
    values: list[str] = []
    for match in re.finditer(pattern, text):
        group = match.group(1) if match.lastindex else match.group(0)
        value = group.strip()
        if value and value not in values:
            values.append(value)
    return values


def default_configs() -> list[FieldConfig]:
    return [
        FieldConfig(key=key, label=detector["label"], pattern=detector["pattern"])
        for key, detector in DETECTORS.items()
    ]


def extract_with_confidence(
    text: str, fields: list[FieldConfig] | None = None
) -> tuple[dict[str, str], dict[str, str]]:
    configs = fields if fields is not None else default_configs()
    extracted: dict[str, str] = {}
    confidence: dict[str, str] = {}
    for config in configs:
        pattern = config.pattern
        if not pattern and config.key in DETECTORS:
            pattern = DETECTORS[config.key]["pattern"]
        if not pattern:
            continue
        values = find_all_values(text, pattern)
        if not values:
            confidence[config.key] = "low"
            continue
        extracted[config.key] = clean_value(config.key, values[0])
        confidence[config.key] = "high" if len(values) == 1 else "medium"
    return extracted, confidence


def extract_fields(text: str, fields: list[FieldConfig] | None = None) -> dict[str, str]:
    extracted, _ = extract_with_confidence(text, fields)
    return extracted
