import os
from collections import Counter
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import extraction, ingestion
from .models import Extraction, ValidationRequest
from .storage import Storage

FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"


def create_app(data_dir: str | None = None) -> FastAPI:
    app = FastAPI(title="IDP — Intelligent Document Processing")
    storage = Storage(data_dir or os.environ.get("IDP_DATA_DIR", "data"))

    @app.post("/api/documents")
    async def upload_document(file: UploadFile = File(...)):
        raw = await file.read()
        items = ingestion.ingest_upload(file.filename or "document", raw, storage)
        return {"documents": [doc.model_dump() for doc in items]}

    @app.get("/api/documents")
    def list_documents():
        return [doc.model_dump() for doc in storage.list_documents()]

    @app.get("/api/documents/{doc_id}")
    def get_document(doc_id: str):
        doc = storage.get_document(doc_id)
        if doc is None:
            raise HTTPException(status_code=404, detail="Document introuvable")
        return doc.model_dump()

    @app.post("/api/documents/{doc_id}/extract")
    def run_extraction(doc_id: str):
        doc = storage.get_document(doc_id)
        if doc is None:
            raise HTTPException(status_code=404, detail="Document introuvable")
        result = Extraction(
            document_id=doc_id,
            fields=extraction.extract_fields(doc.text),
            status="pending",
            updated_at=ingestion.utcnow(),
        )
        storage.save_extraction(result)
        return result.model_dump()

    @app.get("/api/extractions")
    def list_extractions(status: str | None = None):
        items = storage.list_extractions()
        if status:
            items = [item for item in items if item.status == status]
        return [item.model_dump() for item in items]

    @app.put("/api/extractions/{doc_id}")
    def validate_extraction(doc_id: str, request: ValidationRequest):
        if storage.get_document(doc_id) is None:
            raise HTTPException(status_code=404, detail="Document introuvable")
        if request.decision not in ("validated", "rejected"):
            raise HTTPException(status_code=422, detail="Decision invalide")
        result = Extraction(
            document_id=doc_id,
            fields=request.fields,
            status=request.decision,
            updated_at=ingestion.utcnow(),
        )
        storage.save_extraction(result)
        return result.model_dump()

    @app.get("/api/stats")
    def get_stats():
        documents = storage.list_documents()
        extractions = storage.list_extractions()
        return {
            "documents": len(documents),
            "extractions": dict(Counter(item.status for item in extractions)),
            "classifications": dict(
                Counter(doc.classification for doc in documents if doc.classification)
            ),
        }

    if FRONTEND_DIR.exists():
        app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")

        @app.get("/")
        def index():
            return FileResponse(FRONTEND_DIR / "index.html")

    return app


app = create_app()
