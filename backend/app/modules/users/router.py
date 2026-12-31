from fastapi import APIRouter, status

from app.core.deps import SessionDep
from app.modules.auth.dependencies import AdminUser, CurrentUser
from app.modules.users import service
from app.modules.users.models import User
from app.modules.users.schemas import UserCreate, UserOut

router = APIRouter(prefix="/users", tags=["users"])


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def create_user(body: UserCreate, admin: AdminUser, session: SessionDep) -> User:
    return await service.create(session, admin=admin, body=body)


@router.get("", response_model=list[UserOut])
async def list_users(user: CurrentUser, session: SessionDep) -> list[User]:
    return await service.list_for_organisation(session, user.organisation_id)
