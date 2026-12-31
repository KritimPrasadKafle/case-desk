"""Imports every module's models so that Base.metadata is complete.
Used by Alembic and by anything that needs the full schema."""

from app.modules.audit.models import AuditEvent
from app.modules.cases.models import Case
from app.modules.documents.models import Document
from app.modules.organisations.models import Organisation
from app.modules.outbox.models import OutboxEvent
from app.modules.rules.models import Rule
from app.modules.students.models import Student
from app.modules.users.models import User

__all__ = [
    "AuditEvent",
    "Case",
    "Document",
    "Organisation",
    "OutboxEvent",
    "Rule",
    "Student",
    "User",
]
