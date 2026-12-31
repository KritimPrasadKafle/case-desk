import re
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.storage import Storage
from app.modules.audit import service as audit
from app.modules.cases.models import Case
from app.modules.documents.exceptions import (
    ContentDoesNotMatchType,
    EmptyFile,
    FileTooLarge,
    UnsupportedFileType,
)
from app.modules.documents.models import Document
from app.modules.outbox import service as outbox
from app.modules.users.models import User

# The first bytes of each accepted type. The declared content type comes from
# the client and cannot be trusted alone.
_MAGIC = {
    "application/pdf": (b"%PDF-",),
    "image/jpeg": (b"\xff\xd8\xff",),
    "image/png": (b"\x89PNG\r\n\x1a\n",),
}


def max_upload_bytes() -> int:
    return get_settings().max_upload_mb * 1024 * 1024


def safe_filename(name: str | None) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", (name or "document").rsplit("/", 1)[-1])
    return cleaned.strip("._")[:120] or "document"


def validate_upload(content_type: str, data: bytes) -> None:
    if content_type not in _MAGIC:
        raise UnsupportedFileType()
    if len(data) > max_upload_bytes():
        raise FileTooLarge(f"File is larger than {get_settings().max_upload_mb} MB")
    if not data:
        raise EmptyFile()
    if not data.startswith(_MAGIC[content_type]):
        raise ContentDoesNotMatchType()


async def upload(
    session: AsyncSession,
    *,
    case: Case,
    user: User,
    filename: str | None,
    content_type: str,
    data: bytes,
    storage: Storage,
) -> Document:
    """Store a file and record it. The document row, its audit event and the
    message that starts processing are written in one transaction."""
    validate_upload(content_type, data)

    document_id = uuid.uuid4()
    name = safe_filename(filename)
    storage_key = f"{user.organisation_id}/{case.id}/{document_id}/{name}"
    # Stored first: an orphaned file (if the transaction later fails) is
    # harmless, while a row pointing at a missing file is not.
    await storage.save(storage_key, data, content_type)

    document = Document(
        id=document_id,
        organisation_id=user.organisation_id,
        case_id=case.id,
        filename=name,
        content_type=content_type,
        size_bytes=len(data),
        storage_key=storage_key,
        uploaded_by=user.id,
    )
    session.add(document)
    await session.flush()
    await audit.record(
        session,
        organisation_id=user.organisation_id,
        actor_id=user.id,
        action="document.uploaded",
        entity_type="document",
        entity_id=document.id,
        data={"case_id": str(case.id), "filename": name, "size_bytes": len(data)},
    )
    await outbox.enqueue(
        session,
        get_settings().document_queue,
        {"document_id": str(document.id), "organisation_id": str(user.organisation_id)},
    )
    await session.refresh(document)
    return document


async def list_for_case(session: AsyncSession, case: Case) -> list[Document]:
    result = await session.execute(
        select(Document)
        .where(Document.case_id == case.id, Document.organisation_id == case.organisation_id)
        .order_by(Document.created_at)
    )
    return list(result.scalars())
