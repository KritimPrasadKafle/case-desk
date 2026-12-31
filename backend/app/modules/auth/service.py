import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import set_tenant
from app.core.security import create_access_token, hash_password, verify_password
from app.modules.audit import service as audit
from app.modules.auth.exceptions import InvalidCredentials, RegistrationClosed
from app.modules.auth.schemas import RegisterOrganisation, Token
from app.modules.organisations.models import Organisation
from app.modules.users import service as users_service
from app.modules.users.exceptions import EmailAlreadyRegistered
from app.modules.users.models import Role, User

# Verified when the email is unknown, so response time does not reveal which emails exist.
_DUMMY_HASH = hash_password("not-a-real-password")


def issue_token(user: User) -> Token:
    return Token(
        access_token=create_access_token(
            user_id=user.id, organisation_id=user.organisation_id, role=user.role
        )
    )


async def register_organisation(session: AsyncSession, body: RegisterOrganisation) -> User:
    """Create a consultancy and its first admin user, in one transaction."""
    if not get_settings().allow_registration:
        raise RegistrationClosed()
    if await users_service.find_by_email(session, body.email) is not None:
        raise EmailAlreadyRegistered()

    organisation_id = uuid.uuid4()
    await set_tenant(session, organisation_id)
    session.add(Organisation(id=organisation_id, name=body.organisation_name))
    await session.flush()

    user = User(
        id=uuid.uuid4(),
        organisation_id=organisation_id,
        email=body.email.lower(),
        full_name=body.full_name,
        password_hash=hash_password(body.password),
        role=Role.ADMIN.value,
    )
    session.add(user)
    await session.flush()
    await audit.record(
        session,
        organisation_id=organisation_id,
        actor_id=user.id,
        action="organisation.registered",
        entity_type="organisation",
        entity_id=organisation_id,
    )
    return user


async def authenticate(session: AsyncSession, email: str, password: str) -> User:
    user = await users_service.find_by_email(session, email)
    password_ok = verify_password(password, user.password_hash if user else _DUMMY_HASH)
    if user is None or not password_ok or not user.is_active:
        raise InvalidCredentials()

    await set_tenant(session, user.organisation_id)
    await audit.record(
        session,
        organisation_id=user.organisation_id,
        actor_id=user.id,
        action="user.logged_in",
        entity_type="user",
        entity_id=user.id,
    )
    return user
