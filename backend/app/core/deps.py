from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session

# FastAPI caches a dependency per request, so every route, dependency and
# service in one request shares this one session and its one transaction.
SessionDep = Annotated[AsyncSession, Depends(get_session)]
