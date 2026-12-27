from app.extraction import extract_fields, extract_with_confidence
from app.models import FieldConfig

INVOICE_TEXT = """Facture n° FA-2025-001
Date : 15/01/2025
Client : Dupont SARL
Total TTC : 1 250,50 €
Contact : contact@fournisseur.fr
"""


def test_extract_invoice_fields():
    fields = extract_fields(INVOICE_TEXT)
    assert fields["numero"] == "FA-2025-001"
    assert fields["date"] == "15/01/2025"
    assert fields["montant_total"] == "1250.50"
    assert fields["devise"] == "€"
    assert fields["email"] == "contact@fournisseur.fr"


def test_extract_iso_date():
    fields = extract_fields("Invoice 2025-02-10 total 42 EUR")
    assert fields["date"] == "2025-02-10"
    assert fields["montant_total"] == "42"
    assert fields["devise"] == "EUR"


def test_empty_text():
    assert extract_fields("") == {}


def test_confidence_high_single_occurrence():
    fields, confidence = extract_with_confidence("Facture n° FA-2025-001")
    assert fields["numero"] == "FA-2025-001"
    assert confidence["numero"] == "high"


def test_confidence_medium_multiple_values():
    _, confidence = extract_with_confidence("Dates : 01/01/2025 et 02/02/2025")
    assert confidence["date"] == "medium"


def test_confidence_low_missing_field():
    fields, confidence = extract_with_confidence(
        "Aucun contenu pertinent",
        [FieldConfig(key="email", label="Email", pattern=None)],
    )
    assert fields == {}
    assert confidence["email"] == "low"
