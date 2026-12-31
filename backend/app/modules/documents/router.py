from typing import Annotated

from fastapi import APIRouter, Depends, UploadFile, status

from app.core.deps import SessionDep
from app.core.storage import Storage, get_storage
from app.modules.auth.dependencies import CurrentUser
from app.modules.cases.dependencies import ValidCase
from app.modules.documents import service
from app.modules.documents.models import Document
from app.modules.documents.schemas import DocumentOut

router = APIRouter(prefix="/cases/{case_id}/documents", tags=["documents"])

StorageDep = Annotated[Storage, Depends(get_storage)]


@router.post("", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile,
    case: ValidCase,
    user: CurrentUser,
    session: SessionDep,
    storage: StorageDep,
) -> Document:
    # Read one byte past the limit: enough to know the file is too big without
    # pulling an arbitrarily large upload into memory.
    data = await file.read(service.max_upload_bytes() + 1)
    return await service.upload(
        session,
        case=case,
        user=user,
        filename=file.filename,
        content_type=file.content_type or "",
        data=data,
        storage=storage,
    )


@router.get("", response_model=list[DocumentOut])
async def list_documents(case: ValidCase, session: SessionDep) -> list[Document]:
    return await service.list_for_case(session, case)
