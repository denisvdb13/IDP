import pytest
from fastapi.testclient import TestClient

from app.main import create_app

INVOICE_TEXT = "Facture n° FA-2025-001\nDate : 15/01/2025\nTotal TTC : 1 250,50 €\nContact : contact@fournisseur.fr\n"
DELIVERY_TEXT = "Bon de livraison n° BL-77\nTrack: ABC123\nDate : 20/01/2025\n"


@pytest.fixture
def client(tmp_path):
    app = create_app(str(tmp_path), start_inbox=False)
    with TestClient(app) as test_client:
        yield test_client


def upload(client: TestClient, filename: str, content: str) -> dict:
    response = client.post(
        "/api/documents",
        files={"file": (filename, content.encode(), "text/plain")},
    )
    assert response.status_code == 200
    return response.json()["documents"][0]


def test_default_types_seeded(client):
    types = client.get("/api/document-types").json()
    assert {t["id"] for t in types} == {"facture", "commande", "releve", "rh"}
    facture = next(t for t in types if t["id"] == "facture")
    assert {f["key"] for f in facture["fields"]} == {
        "numero",
        "date",
        "montant_total",
        "devise",
        "email",
    }


def test_create_update_delete_type(client):
    response = client.post(
        "/api/document-types",
        json={
            "name": "Bon de livraison",
            "prompt": "Bons de livraison : extraire le numéro de suivi.",
            "keywords": ["bon de livraison"],
            "fields": [{"key": "tracking", "label": "N° de suivi", "pattern": r"Track:\s*([A-Z0-9]+)"}],
        },
    )
    assert response.status_code == 200
    created = response.json()
    assert created["id"] == "bon-de-livraison"
    assert created["prompt"] == "Bons de livraison : extraire le numéro de suivi."

    response = client.put(
        "/api/document-types/bon-de-livraison",
        json={"name": "Bon de livraison UTC", "keywords": ["bon de livraison"], "fields": []},
    )
    assert response.status_code == 200
    assert response.json()["name"] == "Bon de livraison UTC"

    assert client.delete("/api/document-types/bon-de-livraison").status_code == 200
    assert client.get("/api/document-types/bon-de-livraison").status_code == 404
    assert client.delete("/api/document-types/bon-de-livraison").status_code == 404


def test_suggest_fields_endpoint(client):
    doc = upload(client, "facture.txt", INVOICE_TEXT)
    response = client.post(
        "/api/document-types/suggest-fields",
        json={"document_ids": [doc["id"]]},
    )
    assert response.status_code == 200
    result = response.json()
    assert result["total_samples"] == 1
    keys = {s["key"] for s in result["suggestions"]}
    assert {"numero", "date", "montant_total", "email"} <= keys
    assert result["keyword_suggestions"] == []

    response = client.post(
        "/api/document-types/suggest-fields",
        json={"document_ids": [doc["id"]], "with_classification": True},
    )
    assert response.status_code == 200
    keyword_keys = {s["keyword"] for s in response.json()["keyword_suggestions"]}
    assert "facture" in keyword_keys

    assert (
        client.post("/api/document-types/suggest-fields", json={"document_ids": []}).status_code
        == 200
    )


def test_suggest_fields_no_documents_422(client):
    response = client.post("/api/document-types/suggest-fields", json={"document_ids": []})
    assert response.status_code == 422


def test_test_extraction_endpoint(client):
    doc = upload(client, "livraison.txt", DELIVERY_TEXT)
    response = client.post(
        "/api/document-types/test-extraction",
        json={
            "document_id": doc["id"],
            "fields": [{"key": "tracking", "label": "Suivi", "pattern": r"Track:\s*([A-Z0-9]+)"}],
        },
    )
    assert response.status_code == 200
    assert response.json()["fields"] == {"tracking": "ABC123"}
    assert response.json()["confidence"]["tracking"] == "high"


def test_type_driven_classification_and_extraction(client):
    client.post(
        "/api/document-types",
        json={
            "name": "Bon de livraison",
            "keywords": ["bon de livraison"],
            "fields": [{"key": "tracking", "label": "N° de suivi", "pattern": r"Track:\s*([A-Z0-9]+)"}],
        },
    )
    doc = upload(client, "livraison.txt", DELIVERY_TEXT)
    assert doc["classification"] == "bon-de-livraison"

    extraction = client.get("/api/extractions").json()
    saved = next(e for e in extraction if e["document_id"] == doc["id"])
    assert saved["fields"] == {"tracking": "ABC123"}
