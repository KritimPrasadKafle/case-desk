from fastapi import APIRouter, status

from app.core.deps import SessionDep
from app.modules.auth import service
from app.modules.auth.dependencies import CurrentUser
from app.modules.auth.schemas import Login, RegisterOrganisation, Token
from app.modules.users.models import User
from app.modules.users.schemas import UserOut

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=Token, status_code=status.HTTP_201_CREATED)
async def register_organisation(body: RegisterOrganisation, session: SessionDep) -> Token:
    """Create a consultancy and its first admin user."""
    user = await service.register_organisation(session, body)
    return service.issue_token(user)


@router.post("/login", response_model=Token)
async def login(body: Login, session: SessionDep) -> Token:
    user = await service.authenticate(session, body.email, body.password)
    return service.issue_token(user)


@router.get("/me", response_model=UserOut)
async def me(user: CurrentUser) -> User:
    return user
