import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit import service as audit
from app.modules.students.exceptions import StudentNotFound
from app.modules.students.models import Student
from app.modules.students.schemas import StudentCreate
from app.modules.users.models import User


async def create(session: AsyncSession, *, user: User, body: StudentCreate) -> Student:
    student = Student(id=uuid.uuid4(), organisation_id=user.organisation_id, **body.model_dump())
    session.add(student)
    await session.flush()
    await audit.record(
        session,
        organisation_id=user.organisation_id,
        actor_id=user.id,
        action="student.created",
        entity_type="student",
        entity_id=student.id,
        data={"consent_given": student.consent_given},
    )
    return student


async def list_for_organisation(session: AsyncSession, organisation_id: uuid.UUID) -> list[Student]:
    result = await session.execute(
        select(Student)
        .where(Student.organisation_id == organisation_id)
        .order_by(Student.created_at.desc())
    )
    return list(result.scalars())


async def get_in_organisation(
    session: AsyncSession, student_id: uuid.UUID, organisation_id: uuid.UUID
) -> Student:
    student = (
        await session.execute(
            select(Student).where(
                Student.id == student_id, Student.organisation_id == organisation_id
            )
        )
    ).scalar_one_or_none()
    if student is None:
        raise StudentNotFound()
    return student
