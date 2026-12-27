from app.inbox import inbox_status, process_inbox
from app.storage import Storage

INVOICE_TEXT = "Facture n° FA-2025-001\nDate : 15/01/2025\nTotal TTC : 1 250,50 €\n"


def test_process_inbox_ingests_new_files(tmp_path):
    storage = Storage(str(tmp_path / "data"))
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    (inbox / "facture.txt").write_text(INVOICE_TEXT, encoding="utf-8")
    (inbox / "notes.bin").write_bytes(b"\x00\x01binary")

    items = process_inbox(storage, str(inbox))
    assert len(items) == 1
    assert items[0].filename == "facture.txt"
    assert items[0].classification == "facture"

    assert process_inbox(storage, str(inbox)) == []

    (inbox / "facture.txt").write_text(INVOICE_TEXT + "Facture n° FA-2025-002\n", encoding="utf-8")
    assert len(process_inbox(storage, str(inbox))) == 1


def test_inbox_status(tmp_path):
    storage = Storage(str(tmp_path / "data"))
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    (inbox / "facture.txt").write_text(INVOICE_TEXT, encoding="utf-8")

    status = inbox_status(storage, str(inbox))
    assert status["inbox_dir"] == str(inbox)
    assert status["files"] == ["facture.txt"]
    assert status["tracked"] == 0

    process_inbox(storage, str(inbox))
    assert inbox_status(storage, str(inbox))["tracked"] == 1
