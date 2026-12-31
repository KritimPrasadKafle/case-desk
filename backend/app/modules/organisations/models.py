from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, CreatedAtMixin, IdMixin


class Organisation(IdMixin, CreatedAtMixin, Base):
    """A consultancy. Every other tenant-owned row points at one."""

    __tablename__ = "organisations"

    name: Mapped[str] = mapped_column(String(200), nullable=False)
