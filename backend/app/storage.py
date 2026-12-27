import json
import threading
from pathlib import Path

from .models import DocumentItem, Extraction


class Storage:
    def __init__(self, data_dir: str):
        self.data_dir = Path(data_dir)
        self.files_dir = self.data_dir / "files"
        self.files_dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._documents: dict[str, DocumentItem] = self._load(
            self.data_dir / "documents.json", DocumentItem
        )
        self._extractions: dict[str, Extraction] = self._load(
            self.data_dir / "extractions.json", Extraction
        )

    def _load(self, path: Path, model: type) -> dict:
        if not path.exists():
            return {}
        raw = json.loads(path.read_text(encoding="utf-8"))
        return {key: model.model_validate(value) for key, value in raw.items()}

    def _dump(self, path: Path, items: dict) -> None:
        data = {key: value.model_dump() for key, value in items.items()}
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    def save_file(self, doc_id: str, filename: str, raw: bytes) -> str:
        safe_name = f"{doc_id}_{Path(filename).name}"
        (self.files_dir / safe_name).write_bytes(raw)
        return safe_name

    def add_document(self, doc: DocumentItem) -> None:
        with self._lock:
            self._documents[doc.id] = doc
            self._dump(self.data_dir / "documents.json", self._documents)

    def get_document(self, doc_id: str) -> DocumentItem | None:
        return self._documents.get(doc_id)

    def list_documents(self) -> list[DocumentItem]:
        return sorted(
            self._documents.values(), key=lambda d: d.created_at, reverse=True
        )

    def save_extraction(self, extraction: Extraction) -> None:
        with self._lock:
            self._extractions[extraction.document_id] = extraction
            self._dump(self.data_dir / "extractions.json", self._extractions)

    def get_extraction(self, doc_id: str) -> Extraction | None:
        return self._extractions.get(doc_id)

    def list_extractions(self) -> list[Extraction]:
        return list(self._extractions.values())
