import pytest
from fastapi.testclient import TestClient

from app.main import create_app

INVOICE_TEXT = "Facture n° FA-2025-001\nDate : 15/01/2025\nTotal TTC : 1 250,50 €\n"


@pytest.fixture
def client(tmp_path):
    app = create_app(str(tmp_path), start_inbox=False)
    with TestClient(app) as test_client:
        yield test_client


def upload_invoice(client: TestClient) -> str:
    response = client.post(
        "/api/documents",
        files={"file": ("facture.txt", INVOICE_TEXT.encode(), "text/plain")},
    )
    assert response.status_code == 200
    return response.json()["documents"][0]["id"]


def test_upload_and_list(client):
    doc_id = upload_invoice(client)
    documents = client.get("/api/documents").json()
    assert len(documents) == 1
    assert documents[0]["id"] == doc_id
    assert documents[0]["classification"] == "facture"


def test_extraction_pending_then_validated(client):
    doc_id = upload_invoice(client)
    pending = client.get("/api/extractions", params={"status": "pending"}).json()
    assert len(pending) == 1

    response = client.put(
        f"/api/extractions/{doc_id}",
        json={
            "fields": {"numero": "FA-2025-001", "montant_total": "1250.50"},
            "decision": "validated",
        },
    )
    assert response.status_code == 200
    assert response.json()["status"] == "validated"
    assert response.json()["fields"]["numero"] == "FA-2025-001"

    assert client.get("/api/extractions", params={"status": "pending"}).json() == []
    stats = client.get("/api/stats").json()
    assert stats["documents"] == 1
    assert stats["extractions"]["validated"] == 1


def test_reextract_resets_to_pending(client):
    doc_id = upload_invoice(client)
    client.put(
        f"/api/extractions/{doc_id}",
        json={"fields": {}, "decision": "validated"},
    )
    response = client.post(f"/api/documents/{doc_id}/extract")
    assert response.status_code == 200
    assert response.json()["status"] == "pending"
    assert response.json()["fields"]["numero"] == "FA-2025-001"


def test_unknown_document_404(client):
    assert client.get("/api/documents/does-not-exist").status_code == 404
    assert client.post("/api/documents/does-not-exist/extract").status_code == 404
    assert (
        client.put(
            "/api/extractions/does-not-exist",
            json={"fields": {}, "decision": "validated"},
        ).status_code
        == 404
    )


def test_invalid_decision_422(client):
    doc_id = upload_invoice(client)
    response = client.put(
        f"/api/extractions/{doc_id}",
        json={"fields": {}, "decision": "maybe"},
    )
    assert response.status_code == 422
