"""Who is calling, and are they allowed. Routes declare what they need
(`CurrentUser`, `AdminUser`, `ReviewerUser`) and FastAPI resolves it."""

import uuid
from collections.abc import Callable
from typing import Annotated

import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.db import set_tenant
from app.core.deps import SessionDep
from app.core.exceptions import Unauthenticated
from app.core.security import decode_access_token
from app.modules.auth.exceptions import InsufficientRole
from app.modules.users.models import Role, User

_bearer = HTTPBearer(auto_error=False)


async def get_current_user(
    session: SessionDep,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User:
    if credentials is None:
        raise Unauthenticated()
    try:
        payload = decode_access_token(credentials.credentials)
        user_id = uuid.UUID(payload["sub"])
        organisation_id = uuid.UUID(payload["org"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise Unauthenticated() from None

    # Scope the transaction first; every later query in this request is tenant-bound.
    await set_tenant(session, organisation_id)
    user = await session.get(User, user_id)
    if user is None or not user.is_active or user.organisation_id != organisation_id:
        raise Unauthenticated()
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_roles(*roles: Role) -> Callable:
    allowed = {r.value for r in roles}

    async def checker(user: CurrentUser) -> User:
        if user.role not in allowed:
            raise InsufficientRole()
        return user

    return checker


AdminUser = Annotated[User, Depends(require_roles(Role.ADMIN))]
