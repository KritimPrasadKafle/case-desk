import uuid
from datetime import datetime

from app.core.schemas import AppModel
from app.modules.documents.models import DocumentStatus


class DocumentOut(AppModel):
    id: uuid.UUID
    case_id: uuid.UUID
    filename: str
    content_type: str
    size_bytes: int
    doc_type: str | None
    status: DocumentStatus
    uploaded_by: uuid.UUID | None
    created_at: datetime
