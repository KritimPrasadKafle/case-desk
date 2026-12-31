from fastapi import APIRouter, status

from app.core.deps import SessionDep
from app.modules.auth.dependencies import CurrentUser
from app.modules.students import service
from app.modules.students.dependencies import ValidStudent
from app.modules.students.models import Student
from app.modules.students.schemas import StudentCreate, StudentOut

router = APIRouter(prefix="/students", tags=["students"])


@router.post("", response_model=StudentOut, status_code=status.HTTP_201_CREATED)
async def create_student(body: StudentCreate, user: CurrentUser, session: SessionDep) -> Student:
    return await service.create(session, user=user, body=body)


@router.get("", response_model=list[StudentOut])
async def list_students(user: CurrentUser, session: SessionDep) -> list[Student]:
    return await service.list_for_organisation(session, user.organisation_id)


@router.get("/{student_id}", response_model=StudentOut)
async def get_student(student: ValidStudent) -> Student:
    return student
