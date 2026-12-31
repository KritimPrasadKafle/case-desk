"""Database engine, session handling and tenant scoping.

One request = one transaction. The tenant is set with a transaction-local
setting that the row-level security policies read, so a query that forgets its
organisation filter still cannot see another firm's rows.
"""

import uuid
from collections.abc import AsyncIterator
from datetime import datetime

from sqlalchemy import DateTime, MetaData, Uuid, func, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.pool import NullPool

from app.core.config import get_settings

settings = get_settings()

engine = create_async_engine(
    settings.database_url,
    # Tests open and close event loops; pooled asyncpg connections do not survive that.
    poolclass=NullPool if settings.env == "test" else None,
)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)

# Explicit names for every key and index, following PostgreSQL's own style.
# Without this, names are generated differently by the ORM and by the database,
# and later migrations cannot reliably refer to a constraint by name.
NAMING_CONVENTION = {
    "ix": "%(column_0_label)s_idx",
    "uq": "%(table_name)s_%(column_0_name)s_key",
    "ck": "%(table_name)s_%(constraint_name)s_check",
    "fk": "%(table_name)s_%(column_0_name)s_fkey",
    "pk": "%(table_name)s_pkey",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class IdMixin:
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)


class CreatedAtMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


async def get_session() -> AsyncIterator[AsyncSession]:
    """One session, and so one transaction, per request: commit if the request
    succeeded, roll everything back if it raised."""
    async with SessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def set_tenant(session: AsyncSession, organisation_id: uuid.UUID | str) -> None:
    """Scope the current transaction to one organisation (read by RLS policies)."""
    await session.execute(
        text("select set_config('app.current_org', :org, true)"),
        {"org": str(organisation_id)},
    )


async def enable_auth_lookup(session: AsyncSession) -> None:
    """Allow reading users across organisations, for sign-in and email checks only."""
    await session.execute(text("select set_config('app.auth_lookup', 'on', true)"))


async def disable_auth_lookup(session: AsyncSession) -> None:
    await session.execute(text("select set_config('app.auth_lookup', 'off', true)"))


async def assert_role_respects_rls() -> None:
    """Refuse to run as a role that bypasses row-level security."""
    async with engine.connect() as conn:
        row = (
            await conn.execute(
                text("select rolsuper, rolbypassrls from pg_roles where rolname = current_user")
            )
        ).one()
    if row.rolsuper or row.rolbypassrls:
        raise RuntimeError(
            "The database role is a superuser or has BYPASSRLS; tenant isolation "
            "would not be enforced. Connect as the application role instead."
        )
