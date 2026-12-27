from email.message import EmailMessage

from app.ingestion import ingest_upload, parse_eml
from app.storage import Storage

INVOICE_TEXT = "Facture n° FA-2025-001\nDate : 15/01/2025\nTotal TTC : 1 250,50 €\n"


def build_eml() -> bytes:
    msg = EmailMessage()
    msg["Subject"] = "Votre facture FA-2025-001"
    msg["From"] = "compta@fournisseur.fr"
    msg.set_content("Bonjour, veuillez trouver la facture en pièce jointe. Montant total TTC.")
    msg.add_attachment(
        INVOICE_TEXT.encode(),
        maintype="text",
        subtype="plain",
        filename="facture.txt",
    )
    return msg.as_bytes()


def test_parse_eml():
    parsed = parse_eml(build_eml())
    assert parsed["subject"] == "Votre facture FA-2025-001"
    assert parsed["sender"] == "compta@fournisseur.fr"
    assert "pièce jointe" in parsed["body"]
    assert len(parsed["attachments"]) == 1
    assert parsed["attachments"][0]["filename"] == "facture.txt"


def test_ingest_eml_creates_email_and_attachments(tmp_path):
    storage = Storage(str(tmp_path))
    items = ingest_upload("mail.eml", build_eml(), storage)
    assert len(items) == 2
    email_doc = next(item for item in items if item.kind == "email")
    att_doc = next(item for item in items if item.kind == "document")
    assert email_doc.subject == "Votre facture FA-2025-001"
    assert len(email_doc.attachments) == 1
    assert att_doc.email_id == email_doc.id
    assert att_doc.classification == "facture"
    assert att_doc.stored_file is not None
    extraction = storage.get_extraction(att_doc.id)
    assert extraction is not None
    assert extraction.status == "pending"
    assert extraction.fields["numero"] == "FA-2025-001"


def test_ingest_txt(tmp_path):
    storage = Storage(str(tmp_path))
    items = ingest_upload("facture.txt", INVOICE_TEXT.encode(), storage)
    assert len(items) == 1
    doc = items[0]
    assert doc.kind == "document"
    assert doc.classification == "facture"
    assert storage.get_extraction(doc.id).fields["montant_total"] == "1250.50"
