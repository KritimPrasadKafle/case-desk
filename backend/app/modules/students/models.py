import uuid

from sqlalchemy import Boolean, ForeignKey, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, CreatedAtMixin, IdMixin


class Student(IdMixin, CreatedAtMixin, Base):
    __tablename__ = "students"

    organisation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organisations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    email: Mapped[str | None] = mapped_column(String(320))
    phone: Mapped[str | None] = mapped_column(String(40))
    # Consent to AI processing of the student's documents, recorded at intake.
    consent_given: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    # Free-text notes the counsellor keeps about the student.
    notes: Mapped[str | None] = mapped_column(Text)
