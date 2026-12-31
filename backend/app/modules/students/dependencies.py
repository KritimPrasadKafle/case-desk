import uuid
from typing import Annotated

from fastapi import Depends

from app.core.deps import SessionDep
from app.modules.auth.dependencies import CurrentUser
from app.modules.students import service
from app.modules.students.models import Student


async def valid_student(student_id: uuid.UUID, user: CurrentUser, session: SessionDep) -> Student:
    """Resolve `{student_id}` in the path to a student of the caller's firm, or 404."""
    return await service.get_in_organisation(session, student_id, user.organisation_id)


ValidStudent = Annotated[Student, Depends(valid_student)]
