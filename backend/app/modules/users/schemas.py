import uuid
from datetime import datetime

from pydantic import EmailStr, Field

from app.core.schemas import AppModel
from app.modules.users.models import Role


class UserCreate(AppModel):
    full_name: str = Field(min_length=1, max_length=200)
    email: EmailStr
    password: str = Field(min_length=10, max_length=200)
    role: Role = Role.COUNSELLOR


class UserOut(AppModel):
    id: uuid.UUID
    organisation_id: uuid.UUID
    email: EmailStr
    full_name: str
    role: Role
    is_active: bool
    created_at: datetime
