from fastapi import APIRouter, status

from app.core.deps import SessionDep
from app.modules.audit.models import AuditEvent
from app.modules.audit.schemas import AuditEventOut
from app.modules.auth.dependencies import CurrentUser
from app.modules.cases import service
from app.modules.cases.dependencies import ValidCase
from app.modules.cases.models import Case, Stage
from app.modules.cases.schemas import CaseCreate, CaseOut, StageChange

router = APIRouter(prefix="/cases", tags=["cases"])


@router.post("", response_model=CaseOut, status_code=status.HTTP_201_CREATED)
async def create_case(body: CaseCreate, user: CurrentUser, session: SessionDep) -> Case:
    return await service.create(session, user=user, body=body)


@router.get("", response_model=list[CaseOut])
async def list_cases(
    user: CurrentUser, session: SessionDep, stage: Stage | None = None
) -> list[Case]:
    return await service.list_for_organisation(session, user.organisation_id, stage)


@router.get("/{case_id}", response_model=CaseOut)
async def get_case(case: ValidCase) -> Case:
    return case


@router.patch("/{case_id}/stage", response_model=CaseOut)
async def change_stage(
    body: StageChange, case: ValidCase, user: CurrentUser, session: SessionDep
) -> Case:
    return await service.change_stage(session, case=case, user=user, body=body)


@router.get("/{case_id}/audit", response_model=list[AuditEventOut])
async def case_audit_trail(case: ValidCase, session: SessionDep) -> list[AuditEvent]:
    return await service.audit_trail(session, case)
