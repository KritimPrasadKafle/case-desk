import uuid
from typing import Annotated

from fastapi import Depends

from app.core.deps import SessionDep
from app.modules.auth.dependencies import CurrentUser
from app.modules.cases import service
from app.modules.cases.models import Case


async def valid_case(case_id: uuid.UUID, user: CurrentUser, session: SessionDep) -> Case:
    """Resolve `{case_id}` in the path to a case of the caller's firm, or 404.
    Every route under /cases/{case_id} depends on this, so the check is written
    and tested once."""
    return await service.get_in_organisation(session, case_id, user.organisation_id)


ValidCase = Annotated[Case, Depends(valid_case)]
