from pydantic import BaseModel


class Attachment(BaseModel):
    filename: str
    content_type: str
    size: int


class DocumentItem(BaseModel):
    id: str
    kind: str
    filename: str
    subject: str | None = None
    sender: str | None = None
    received_at: str | None = None
    email_id: str | None = None
    text: str = ""
    classification: str | None = None
    matched_keywords: list[str] = []
    attachments: list[Attachment] = []
    stored_file: str | None = None
    created_at: str


class Extraction(BaseModel):
    document_id: str
    fields: dict[str, str]
    status: str
    updated_at: str


class ValidationRequest(BaseModel):
    fields: dict[str, str]
    decision: str
