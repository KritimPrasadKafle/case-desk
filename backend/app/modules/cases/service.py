import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit import service as audit
from app.modules.audit.models import AuditEvent
from app.modules.cases.exceptions import CaseNotFound, ReviewerOnlyStage
from app.modules.cases.models import REVIEWER_ONLY_STAGES, Case, Stage
from app.modules.cases.schemas import CaseCreate, StageChange
from app.modules.students import service as students_service
from app.modules.users import service as users_service
from app.modules.users.models import Role, User

_MAY_REVIEW = {Role.REVIEWER.value, Role.ADMIN.value}


async def create(session: AsyncSession, *, user: User, body: CaseCreate) -> Case:
    org = user.organisation_id
    # Both raise NotFound if the id belongs to another firm.
    await students_service.get_in_organisation(session, body.student_id, org)
    if body.assigned_to is not None:
        await users_service.get_in_organisation(session, body.assigned_to, org)

    case = Case(
        id=uuid.uuid4(),
        organisation_id=org,
        student_id=body.student_id,
        destination=body.destination.upper(),
        visa_type=body.visa_type,
        course=body.course,
        assigned_to=body.assigned_to or user.id,
    )
    session.add(case)
    await session.flush()
    await audit.record(
        session,
        organisation_id=org,
        actor_id=user.id,
        action="case.created",
        entity_type="case",
        entity_id=case.id,
        data={"destination": case.destination, "visa_type": case.visa_type},
    )
    await session.refresh(case)
    return case


async def list_for_organisation(
    session: AsyncSession, organisation_id: uuid.UUID, stage: Stage | None = None
) -> list[Case]:
    query = select(Case).where(Case.organisation_id == organisation_id)
    if stage is not None:
        query = query.where(Case.stage == stage.value)
    result = await session.execute(query.order_by(Case.created_at.desc()))
    return list(result.scalars())


async def get_in_organisation(
    session: AsyncSession, case_id: uuid.UUID, organisation_id: uuid.UUID
) -> Case:
    case = (
        await session.execute(
            select(Case).where(Case.id == case_id, Case.organisation_id == organisation_id)
        )
    ).scalar_one_or_none()
    if case is None:
        raise CaseNotFound()
    return case


async def change_stage(session: AsyncSession, *, case: Case, user: User, body: StageChange) -> Case:
    """Move a case to another stage. Approving or returning a file is reserved
    for the licensed reviewer (or an admin): software never approves a file."""
    if body.stage in REVIEWER_ONLY_STAGES and user.role not in _MAY_REVIEW:
        raise ReviewerOnlyStage()

    previous = case.stage
    case.stage = body.stage.value
    await session.flush()
    await audit.record(
        session,
        organisation_id=user.organisation_id,
        actor_id=user.id,
        action="case.stage_changed",
        entity_type="case",
        entity_id=case.id,
        data={"from": previous, "to": case.stage, "comment": body.comment},
    )
    await session.refresh(case)
    return case


async def audit_trail(session: AsyncSession, case: Case) -> list[AuditEvent]:
    """Everything recorded against this case and its documents, oldest first."""
    result = await session.execute(
        select(AuditEvent)
        .where(
            AuditEvent.organisation_id == case.organisation_id,
            (AuditEvent.entity_id == case.id) | (AuditEvent.data["case_id"].astext == str(case.id)),
        )
        .order_by(AuditEvent.created_at, AuditEvent.id)
    )
    return list(result.scalars())
