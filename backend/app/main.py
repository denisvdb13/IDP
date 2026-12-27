import os
import re
import threading
import unicodedata
from collections import Counter
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import discovery, extraction, ingestion
from .actions import run_actions
from .inbox import inbox_status, process_inbox
from .models import (
    DocumentType,
    Extraction,
    SuggestRequest,
    TestExtractionRequest,
    TypeRequest,
    ValidationRequest,
)
from .storage import Storage
from .utils import utcnow

FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"


def slugify(name: str) -> str:
    normalized = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", normalized.lower()).strip("-")
    return slug or "type"


def create_app(data_dir: str | None = None, start_inbox: bool = True) -> FastAPI:
    storage = Storage(data_dir or os.environ.get("IDP_DATA_DIR", "data"))
    inbox_dir = os.environ.get("IDP_INBOX_DIR", str(storage.data_dir / "inbox"))

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        stop = threading.Event()
        thread = None
        if start_inbox:
            interval = float(os.environ.get("IDP_INBOX_INTERVAL", "5"))

            def watch() -> None:
                while not stop.is_set():
                    process_inbox(storage, inbox_dir)
                    stop.wait(interval)

            thread = threading.Thread(target=watch, daemon=True)
            thread.start()
        yield
        stop.set()
        if thread:
            thread.join(timeout=2)

    app = FastAPI(title="IDP — Intelligent Document Processing", lifespan=lifespan)
    app.state.storage = storage
    app.state.inbox_dir = inbox_dir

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
        result = ingestion.extract_for_document(storage, doc)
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
            updated_at=utcnow(),
        )
        storage.save_extraction(result)
        actions_results = []
        if request.decision == "validated":
            doc = storage.get_document(doc_id)
            actions_results = run_actions(storage, doc, result)
        return {**result.model_dump(), "actions": actions_results}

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

    @app.post("/api/document-types/suggest-fields")
    def suggest_fields(request: SuggestRequest):
        if request.document_ids:
            documents = [
                storage.get_document(doc_id) for doc_id in request.document_ids
            ]
            documents = [doc for doc in documents if doc is not None]
        else:
            documents = storage.list_documents()
        if not documents:
            raise HTTPException(
                status_code=422, detail="Aucun document source pour la suggestion"
            )
        texts = [doc.text for doc in documents]
        return {
            "suggestions": [
                suggestion.model_dump()
                for suggestion in discovery.suggest_fields(texts)
            ],
            "keyword_suggestions": [
                suggestion.model_dump()
                for suggestion in (
                    discovery.suggest_keywords(texts)
                    if request.with_classification
                    else []
                )
            ],
            "total_samples": len(documents),
        }

    @app.post("/api/document-types/test-extraction")
    def test_extraction(request: TestExtractionRequest):
        doc = storage.get_document(request.document_id)
        if doc is None:
            raise HTTPException(status_code=404, detail="Document introuvable")
        fields, confidence = extraction.extract_with_confidence(
            doc.text, request.fields or None
        )
        return {"fields": fields, "confidence": confidence}

    @app.get("/api/document-types")
    def list_types():
        return [doc_type.model_dump() for doc_type in storage.list_types()]

    @app.post("/api/document-types")
    def create_type(request: TypeRequest):
        type_id = request.id or slugify(request.name)
        existing = storage.get_type(type_id)
        doc_type = DocumentType(
            id=type_id,
            name=request.name,
            prompt=request.prompt,
            keywords=request.keywords,
            fields=request.fields,
            actions=request.actions,
            created_at=existing.created_at if existing else utcnow(),
            updated_at=utcnow(),
        )
        storage.save_type(doc_type)
        return doc_type.model_dump()

    @app.get("/api/document-types/{type_id}")
    def get_type(type_id: str):
        doc_type = storage.get_type(type_id)
        if doc_type is None:
            raise HTTPException(status_code=404, detail="Type de document introuvable")
        return doc_type.model_dump()

    @app.put("/api/document-types/{type_id}")
    def update_type(type_id: str, request: TypeRequest):
        if storage.get_type(type_id) is None:
            raise HTTPException(status_code=404, detail="Type de document introuvable")
        request.id = type_id
        return create_type(request)

    @app.delete("/api/document-types/{type_id}")
    def delete_type(type_id: str):
        if not storage.delete_type(type_id):
            raise HTTPException(status_code=404, detail="Type de document introuvable")
        return {"deleted": type_id}

    @app.get("/api/actions")
    def list_actions(document_id: str | None = None):
        return [entry.model_dump() for entry in storage.list_action_logs(document_id)]

    @app.get("/api/inbox/status")
    def get_inbox_status():
        return inbox_status(storage, inbox_dir)

    @app.post("/api/inbox/process")
    def trigger_inbox():
        items = process_inbox(storage, inbox_dir)
        return {
            "created": len(items),
            "documents": [doc.model_dump() for doc in items],
        }

    if FRONTEND_DIR.exists():
        app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")

        @app.get("/")
        def index():
            return FileResponse(FRONTEND_DIR / "index.html")

    return app


app = create_app()
