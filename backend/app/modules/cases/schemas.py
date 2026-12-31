import uuid
from datetime import datetime

from pydantic import Field

from app.core.schemas import AppModel
from app.modules.cases.models import Stage


class CaseCreate(AppModel):
    student_id: uuid.UUID
    destination: str = Field(default="AU", min_length=2, max_length=2)
    visa_type: str = Field(default="student", max_length=40)
    course: str | None = Field(default=None, max_length=300)
    assigned_to: uuid.UUID | None = None


class StageChange(AppModel):
    stage: Stage
    comment: str | None = Field(default=None, max_length=2000)


class CaseOut(AppModel):
    id: uuid.UUID
    student_id: uuid.UUID
    destination: str
    visa_type: str
    course: str | None
    stage: Stage
    assigned_to: uuid.UUID | None
    created_at: datetime
    updated_at: datetime
