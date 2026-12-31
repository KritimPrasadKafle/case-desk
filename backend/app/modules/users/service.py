import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import disable_auth_lookup, enable_auth_lookup
from app.core.security import hash_password
from app.modules.audit import service as audit
from app.modules.users.exceptions import EmailAlreadyRegistered, UserNotFound
from app.modules.users.models import User
from app.modules.users.schemas import UserCreate


async def find_by_email(session: AsyncSession, email: str) -> User | None:
    """Look a user up across all organisations. Emails are globally unique and
    sign-in happens before the organisation is known, so this is the one query
    that looks past the tenant. The lookup switch is on only for its duration."""
    await enable_auth_lookup(session)
    try:
        return (
            await session.execute(select(User).where(User.email == email.lower()))
        ).scalar_one_or_none()
    finally:
        await disable_auth_lookup(session)


async def create(session: AsyncSession, *, admin: User, body: UserCreate) -> User:
    if await find_by_email(session, body.email) is not None:
        raise EmailAlreadyRegistered()

    user = User(
        id=uuid.uuid4(),
        organisation_id=admin.organisation_id,
        email=body.email.lower(),
        full_name=body.full_name,
        password_hash=hash_password(body.password),
        role=body.role.value,
    )
    session.add(user)
    await session.flush()
    await audit.record(
        session,
        organisation_id=admin.organisation_id,
        actor_id=admin.id,
        action="user.created",
        entity_type="user",
        entity_id=user.id,
        data={"role": user.role},
    )
    return user


async def list_for_organisation(session: AsyncSession, organisation_id: uuid.UUID) -> list[User]:
    result = await session.execute(
        select(User).where(User.organisation_id == organisation_id).order_by(User.created_at)
    )
    return list(result.scalars())


async def get_in_organisation(
    session: AsyncSession, user_id: uuid.UUID, organisation_id: uuid.UUID
) -> User:
    user = (
        await session.execute(
            select(User).where(User.id == user_id, User.organisation_id == organisation_id)
        )
    ).scalar_one_or_none()
    if user is None:
        raise UserNotFound()
    return user
