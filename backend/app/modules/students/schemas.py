import uuid
from datetime import datetime

from pydantic import EmailStr, Field

from app.core.schemas import AppModel


class StudentCreate(AppModel):
    full_name: str = Field(min_length=1, max_length=200)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=40)
    consent_given: bool = False
    notes: str | None = Field(default=None, max_length=5000)


class StudentOut(AppModel):
    id: uuid.UUID
    full_name: str
    email: EmailStr | None
    phone: str | None
    consent_given: bool
    notes: str | None
    created_at: datetime
