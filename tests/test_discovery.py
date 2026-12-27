from app.discovery import suggest_fields, suggest_keywords
from app.extraction import extract_fields
from app.models import FieldConfig

INVOICE_TEXT = """Facture n° FA-2025-001
Date : 15/01/2025
Client : Dupont SARL
Total TTC : 1 250,50 €
Contact : contact@fournisseur.fr
Tel : 06 12 34 56 78
IBAN : FR1420041010050500013M02606
"""


def test_suggest_fields_finds_detectors():
    suggestions = suggest_fields([INVOICE_TEXT])
    keys = {s.key for s in suggestions}
    assert {"numero", "date", "montant_total", "devise", "email", "telephone", "iban"} <= keys
    numero = next(s for s in suggestions if s.key == "numero")
    assert numero.examples == ["FA-2025-001"]
    assert numero.occurrences == 1
    assert numero.total_samples == 1


def test_suggest_fields_occurrences_across_samples():
    other = "Facture n° FA-2025-002\nTotal TTC : 99 €"
    suggestions = suggest_fields([INVOICE_TEXT, other])
    numero = next(s for s in suggestions if s.key == "numero")
    assert numero.occurrences == 2
    assert numero.total_samples == 2
    assert len(numero.examples) == 2


def test_suggest_fields_empty():
    assert suggest_fields(["Aucun contenu pertinent"]) == []


def test_suggest_keywords():
    texts = [
        "Facture n° FA-2025-001\nTotal TTC : 100 €",
        "Facture n° FA-2025-002\nMontant total TTC",
    ]
    suggestions = suggest_keywords(texts)
    keys = {s.keyword for s in suggestions}
    assert "facture" in keys
    facture = next(s for s in suggestions if s.keyword == "facture")
    assert facture.occurrences == 2
    assert facture.total_samples == 2


def test_suggest_keywords_empty():
    assert suggest_keywords(["le la les de et"]) == []


def test_extract_with_custom_field_config():
    fields = [FieldConfig(key="tracking", label="N° de suivi", pattern=r"Track:\s*([A-Z0-9]+)")]
    result = extract_fields("Bon de livraison Track: ABC123", fields)
    assert result == {"tracking": "ABC123"}


def test_extract_with_config_using_detector_default():
    fields = [FieldConfig(key="date", label="Date", pattern=None)]
    result = extract_fields("Date : 15/01/2025", fields)
    assert result == {"date": "15/01/2025"}
