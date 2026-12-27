from app.extraction import extract_fields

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
