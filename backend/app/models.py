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
    confidence: dict[str, str] = {}
    status: str
    updated_at: str


class ValidationRequest(BaseModel):
    fields: dict[str, str]
    decision: str


class FieldConfig(BaseModel):
    key: str
    label: str
    pattern: str | None = None


class DocumentType(BaseModel):
    id: str
    name: str
    prompt: str = ""
    keywords: list[str] = []
    fields: list[FieldConfig] = []
    created_at: str
    updated_at: str


class TypeRequest(BaseModel):
    id: str | None = None
    name: str
    prompt: str = ""
    keywords: list[str] = []
    fields: list[FieldConfig] = []


class FieldSuggestion(BaseModel):
    key: str
    label: str
    pattern: str
    examples: list[str]
    occurrences: int
    total_samples: int


class KeywordSuggestion(BaseModel):
    keyword: str
    occurrences: int
    total_samples: int


class SuggestRequest(BaseModel):
    document_ids: list[str] = []
    with_classification: bool = False


class TestExtractionRequest(BaseModel):
    document_id: str
    fields: list[FieldConfig] = []
