import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, CreatedAtMixin, IdMixin


class Stage(enum.StrEnum):
    INTAKE = "intake"
    DOCUMENTS = "documents"
    REVIEW = "review"
    RETURNED = "returned"
    APPROVED = "approved"
    LODGED = "lodged"
    CLOSED = "closed"


# Stages only the licensed reviewer (or an admin) may set: the human gate.
REVIEWER_ONLY_STAGES = {Stage.APPROVED, Stage.RETURNED}


class Case(IdMixin, CreatedAtMixin, Base):
    __tablename__ = "cases"

    organisation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organisations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    destination: Mapped[str] = mapped_column(String(2), nullable=False, default="AU")
    visa_type: Mapped[str] = mapped_column(String(40), nullable=False, default="student")
    course: Mapped[str | None] = mapped_column(String(300))
    stage: Mapped[str] = mapped_column(String(20), nullable=False, default=Stage.INTAKE.value)
    assigned_to: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
