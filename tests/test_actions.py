import json

import pytest
from fastapi.testclient import TestClient

from app.main import create_app

DELIVERY_TEXT = "Bon de livraison n° BL-77\nTrack: ABC123\nDate : 20/01/2025\n"


@pytest.fixture
def client(tmp_path):
    app = create_app(str(tmp_path), start_inbox=False)
    with TestClient(app) as test_client:
        yield test_client, tmp_path


def create_delivery_type(client: TestClient, format: str) -> None:
    response = client.post(
        "/api/document-types",
        json={
            "name": "Bon de livraison",
            "keywords": ["bon de livraison"],
            "fields": [
                {"key": "tracking", "label": "N° de suivi", "pattern": r"Track:\s*([A-Z0-9]+)"}
            ],
            "actions": [{"type": "export_folder", "format": format}],
        },
    )
    assert response.status_code == 200


def upload_delivery(client: TestClient) -> dict:
    response = client.post(
        "/api/documents",
        files={"file": ("livraison.txt", DELIVERY_TEXT.encode(), "text/plain")},
    )
    return response.json()["documents"][0]


def validate(client: TestClient, doc_id: str, decision: str = "validated") -> dict:
    response = client.put(
        f"/api/extractions/{doc_id}",
        json={"fields": {"tracking": "ABC123"}, "decision": decision},
    )
    assert response.status_code == 200
    return response.json()


def test_export_json_on_validation(client):
    client, tmp_path = client
    create_delivery_type(client, "json")
    doc = upload_delivery(client)

    result = validate(client, doc["id"])
    assert result["actions"][0]["status"] == "success"

    export_file = tmp_path / "exports" / "bon-de-livraison" / f"{doc['id']}.json"
    assert export_file.exists()
    payload = json.loads(export_file.read_text(encoding="utf-8"))
    assert payload["fields"]["tracking"] == "ABC123"
    assert payload["filename"] == "livraison.txt"

    logs = client.get("/api/actions", params={"document_id": doc["id"]}).json()
    assert len(logs) == 1
    assert logs[0]["status"] == "success"
    assert logs[0]["type_id"] == "bon-de-livraison"


def test_export_csv_on_validation(client):
    client, tmp_path = client
    create_delivery_type(client, "csv")
    doc = upload_delivery(client)

    result = validate(client, doc["id"])
    assert result["actions"][0]["status"] == "success"

    export_file = tmp_path / "exports" / "bon-de-livraison" / f"{doc['id']}.csv"
    assert export_file.exists()
    content = export_file.read_text(encoding="utf-8")
    assert "tracking" in content.splitlines()[0]
    assert "ABC123" in content


def test_no_action_on_reject(client):
    client, tmp_path = client
    create_delivery_type(client, "json")
    doc = upload_delivery(client)

    result = validate(client, doc["id"], decision="rejected")
    assert result["actions"] == []
    assert not (tmp_path / "exports").exists()
    assert client.get("/api/actions").json() == []


def test_validation_without_actions(client):
    client, _ = client
    response = client.post(
        "/api/documents",
        files={
            "file": (
                "facture.txt",
                "Facture n° FA-1\nTotal TTC : 10 €".encode(),
                "text/plain",
            )
        },
    )
    doc = response.json()["documents"][0]
    result = validate(client, doc["id"])
    assert result["actions"] == []
    assert result["status"] == "validated"
