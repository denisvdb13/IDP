import csv
import json
from pathlib import Path

from .models import ActionLogEntry, DocumentItem, Extraction
from .storage import Storage
from .utils import utcnow


def export_document(
    storage: Storage, type_id: str, doc: DocumentItem, extraction: Extraction, format: str
) -> Path:
    export_dir = storage.data_dir / "exports" / type_id
    export_dir.mkdir(parents=True, exist_ok=True)
    if format == "csv":
        path = export_dir / f"{doc.id}.csv"
        field_keys = list(extraction.fields.keys())
        with path.open("w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)
            writer.writerow(["document_id", "filename"] + field_keys)
            writer.writerow(
                [doc.id, doc.filename] + [extraction.fields[key] for key in field_keys]
            )
    else:
        path = export_dir / f"{doc.id}.json"
        payload = {
            "document_id": doc.id,
            "filename": doc.filename,
            "type": type_id,
            "fields": extraction.fields,
            "validated_at": extraction.updated_at,
        }
        path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    return path


def run_actions(
    storage: Storage, doc: DocumentItem, extraction: Extraction
) -> list[dict]:
    doc_type = storage.get_type(doc.classification or "")
    if doc_type is None:
        return []
    results = []
    for action in doc_type.actions:
        if action.type != "export_folder":
            status = "error"
            detail = f"Type d'action non supporté : {action.type}"
        else:
            try:
                path = export_document(
                    storage, doc_type.id, doc, extraction, action.format
                )
                status = "success"
                detail = str(path)
            except Exception as exc:
                status = "error"
                detail = str(exc)
        storage.add_action_log(
            ActionLogEntry(
                document_id=doc.id,
                type_id=doc_type.id,
                action_type=action.type,
                status=status,
                detail=detail,
                executed_at=utcnow(),
            )
        )
        results.append(
            {
                "action": action.type,
                "format": action.format,
                "status": status,
                "detail": detail,
            }
        )
    return results
