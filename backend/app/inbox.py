import json
from pathlib import Path

from .ingestion import ingest_upload
from .models import DocumentItem
from .storage import Storage

SUPPORTED_EXTENSIONS = {".eml", ".pdf", ".txt", ".md", ".csv", ".json", ".xml", ".html"}


def _state_file(storage: Storage) -> Path:
    return storage.data_dir / "inbox_state.json"


def load_inbox_state(storage: Storage) -> dict:
    path = _state_file(storage)
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def process_inbox(storage: Storage, inbox_dir: str) -> list[DocumentItem]:
    inbox = Path(inbox_dir)
    inbox.mkdir(parents=True, exist_ok=True)
    state = load_inbox_state(storage)
    new_state: dict[str, str] = {}
    items: list[DocumentItem] = []
    for file in sorted(inbox.iterdir()):
        if not file.is_file() or file.suffix.lower() not in SUPPORTED_EXTENSIONS:
            continue
        stat = file.stat()
        signature = f"{stat.st_mtime_ns}_{stat.st_size}"
        if state.get(file.name) == signature:
            new_state[file.name] = signature
            continue
        items.extend(ingest_upload(file.name, file.read_bytes(), storage))
        new_state[file.name] = signature
    _state_file(storage).write_text(
        json.dumps(new_state, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return items


def inbox_status(storage: Storage, inbox_dir: str) -> dict:
    inbox = Path(inbox_dir)
    files = (
        [
            file.name
            for file in inbox.iterdir()
            if file.is_file() and file.suffix.lower() in SUPPORTED_EXTENSIONS
        ]
        if inbox.exists()
        else []
    )
    return {
        "inbox_dir": str(inbox),
        "files": files,
        "tracked": len(load_inbox_state(storage)),
    }
