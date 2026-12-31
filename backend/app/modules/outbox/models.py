from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, Index, Integer, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, CreatedAtMixin, IdMixin


class OutboxEvent(IdMixin, CreatedAtMixin, Base):
    """A message waiting to be published.

    Written in the same transaction as the change it announces, so either both
    are saved or neither is. A relay process publishes pending rows afterwards.
    This closes the gap where the app commits, then crashes before publishing.

    No tenant column and no row-level security: the relay must see every firm's
    pending events, and a row holds only identifiers, never document content.
    """

    __tablename__ = "outbox_events"
    __table_args__ = (
        # The relay only ever asks for unpublished rows, oldest first.
        Index(
            "outbox_events_pending_idx",
            "created_at",
            postgresql_where=text("published_at IS NULL"),
        ),
    )

    topic: Mapped[str] = mapped_column(String(120), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_error: Mapped[str | None] = mapped_column(Text)
