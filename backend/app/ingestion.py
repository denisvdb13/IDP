import uuid
from email import policy
from email.parser import BytesParser
from io import BytesIO
from pathlib import Path

from pypdf import PdfReader

from . import classification, extraction
from .models import Attachment, DocumentItem, Extraction
from .storage import Storage
from .utils import utcnow

TEXT_EXTENSIONS = {".txt", ".md", ".csv", ".json", ".xml", ".html", ".eml"}


def read_pdf_text(raw: bytes) -> str:
    reader = PdfReader(BytesIO(raw))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def read_text(filename: str, raw: bytes) -> str:
    suffix = Path(filename).suffix.lower()
    if suffix == ".pdf":
        try:
            return read_pdf_text(raw)
        except Exception:
            return ""
    if suffix in TEXT_EXTENSIONS or b"\x00" not in raw:
        return raw.decode("utf-8", errors="ignore")
    return ""


def parse_eml(raw: bytes) -> dict:
    msg = BytesParser(policy=policy.default).parsebytes(raw)
    body = ""
    attachments = []
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_disposition() == "attachment":
                data = part.get_payload(decode=True) or b""
                attachments.append(
                    {
                        "filename": part.get_filename() or "piece_jointe",
                        "content_type": part.get_content_type(),
                        "data": data,
                    }
                )
            elif part.get_content_type() == "text/plain":
                body += part.get_content()
    elif msg.get_content_type() == "text/plain":
        body = msg.get_content()
    return {
        "subject": str(msg.get("Subject", "")),
        "sender": str(msg.get("From", "")),
        "date": str(msg.get("Date", "")),
        "body": body,
        "attachments": attachments,
    }


def extract_for_document(storage: Storage, doc: DocumentItem) -> Extraction:
    doc_type = storage.get_type(doc.classification or "")
    fields, confidence = extraction.extract_with_confidence(
        doc.text, doc_type.fields if doc_type else None
    )
    return Extraction(
        document_id=doc.id,
        fields=fields,
        confidence=confidence,
        status="pending",
        updated_at=utcnow(),
    )


def _process(storage: Storage, doc: DocumentItem) -> None:
    type_id, matches = classification.classify(
        f"{doc.filename}\n{doc.text}", storage.list_types()
    )
    doc.classification = type_id
    doc.matched_keywords = matches
    storage.add_document(doc)
    storage.save_extraction(extract_for_document(storage, doc))


def ingest_upload(filename: str, raw: bytes, storage: Storage) -> list[DocumentItem]:
    items: list[DocumentItem] = []
    if filename.lower().endswith(".eml"):
        parsed = parse_eml(raw)
        email_id = uuid.uuid4().hex
        email_doc = DocumentItem(
            id=email_id,
            kind="email",
            filename=filename,
            subject=parsed["subject"],
            sender=parsed["sender"],
            received_at=parsed["date"],
            text=f"{parsed['subject']}\n{parsed['body']}",
            created_at=utcnow(),
        )
        email_doc.stored_file = storage.save_file(email_id, filename, raw)
        email_doc.attachments = [
            Attachment(
                filename=att["filename"],
                content_type=att["content_type"],
                size=len(att["data"]),
            )
            for att in parsed["attachments"]
        ]
        _process(storage, email_doc)
        items.append(email_doc)
        for att in parsed["attachments"]:
            att_id = uuid.uuid4().hex
            att_doc = DocumentItem(
                id=att_id,
                kind="document",
                filename=att["filename"],
                email_id=email_id,
                text=read_text(att["filename"], att["data"]),
                created_at=utcnow(),
            )
            att_doc.stored_file = storage.save_file(
                att_id, att["filename"], att["data"]
            )
            _process(storage, att_doc)
            items.append(att_doc)
    else:
        doc_id = uuid.uuid4().hex
        doc = DocumentItem(
            id=doc_id,
            kind="document",
            filename=filename,
            text=read_text(filename, raw),
            created_at=utcnow(),
        )
        doc.stored_file = storage.save_file(doc_id, filename, raw)
        _process(storage, doc)
        items.append(doc)
    return items
