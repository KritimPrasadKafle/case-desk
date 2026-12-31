from datetime import date

from sqlalchemy import Date, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, CreatedAtMixin, IdMixin


class Rule(IdMixin, CreatedAtMixin, Base):
    """One requirement, one row. Shared by all organisations, so it has no tenant
    column and no row-level security. A changed rule is a new version, never an
    edit: past checks must stay explainable. The embedding column arrives in
    phase 2 with pgvector."""

    __tablename__ = "rules"
    __table_args__ = (UniqueConstraint("code", "version", name="rules_code_version_key"),)

    code: Mapped[str] = mapped_column(String(80), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    jurisdiction: Mapped[str] = mapped_column(String(2), nullable=False, index=True)
    visa_type: Mapped[str] = mapped_column(String(40), nullable=False)
    document_type: Mapped[str | None] = mapped_column(String(40))
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    source_url: Mapped[str] = mapped_column(String(600), nullable=False)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_to: Mapped[date | None] = mapped_column(Date)
