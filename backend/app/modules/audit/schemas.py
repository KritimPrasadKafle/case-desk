import uuid
from datetime import datetime
from typing import Any

from app.core.schemas import AppModel


class AuditEventOut(AppModel):
    id: uuid.UUID
    actor_id: uuid.UUID | None
    action: str
    entity_type: str
    entity_id: uuid.UUID | None
    data: dict[str, Any]
    created_at: datetime
