"""Background worker: consumes `documents.uploaded` messages.

Phase 1 only marks the document as picked up, which proves the path from
upload to worker. Phase 2 replaces the body of `handle_document_uploaded` with
classification, extraction and rule checks.

Run with:  python -m app.workers.document_worker
"""

import asyncio
import json
import logging
import uuid

from sqlalchemy import select

import app.models  # noqa: F401  (registers every table; a worker starts without the API)
from app.core.config import get_settings
from app.core.db import SessionLocal, set_tenant
from app.core.logging import configure_logging, request_id_var
from app.core.queue import ATTEMPT_HEADER, declare_topology, retry_queue
from app.modules.audit import service as audit
from app.modules.documents.models import Document, DocumentStatus

logger = logging.getLogger("casedesk.worker")

MAX_ATTEMPTS = 3


async def handle_document_uploaded(document_id: uuid.UUID, organisation_id: uuid.UUID) -> bool:
    """Start processing a document. Returns False when there was nothing to do.

    Idempotent: messages can arrive more than once (the broker and the outbox
    both deliver at-least-once), so the handler checks the document's status
    and acts only if it is still waiting. The row lock stops two workers that
    received the same message from both acting on it.
    """
    async with SessionLocal() as session, session.begin():
        await set_tenant(session, organisation_id)
        document = (
            await session.execute(
                select(Document).where(Document.id == document_id).with_for_update()
            )
        ).scalar_one_or_none()
        if document is None:
            logger.warning("Document %s not found; nothing to do", document_id)
            return False
        if document.status != DocumentStatus.UPLOADED.value:
            logger.info("Document %s already %s; skipping", document_id, document.status)
            return False

        document.status = DocumentStatus.PROCESSING.value
        await audit.record(
            session,
            organisation_id=organisation_id,
            actor_id=None,
            action="document.processing_started",
            entity_type="document",
            entity_id=document.id,
            data={"case_id": str(document.case_id)},
        )
        return True


def should_retry(attempt: int, max_attempts: int = MAX_ATTEMPTS) -> bool:
    """True while a failed message has attempts left."""
    return attempt < max_attempts


async def _process(message, channel, queue_name: str) -> None:
    import aio_pika

    attempt = int((message.headers or {}).get(ATTEMPT_HEADER, 1))
    try:
        payload = json.loads(message.body)
        request_id_var.set(payload.get("event_id", "-"))
        await handle_document_uploaded(
            uuid.UUID(payload["document_id"]), uuid.UUID(payload["organisation_id"])
        )
    except Exception:
        if should_retry(attempt):
            logger.exception("Attempt %s failed; will retry", attempt)
            # Park a copy in the retry queue; it returns to the work queue after a delay.
            await channel.default_exchange.publish(
                aio_pika.Message(
                    body=message.body,
                    content_type=message.content_type,
                    delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
                    headers={ATTEMPT_HEADER: attempt + 1},
                ),
                routing_key=retry_queue(queue_name),
            )
            await message.ack()
        else:
            logger.exception("Attempt %s failed; sending to the dead-letter queue", attempt)
            await message.reject(requeue=False)
    else:
        await message.ack()


async def main() -> None:
    import aio_pika

    settings = get_settings()
    connection = await aio_pika.connect_robust(settings.rabbitmq_url)
    async with connection:
        channel = await connection.channel()
        await channel.set_qos(prefetch_count=4)
        queue = await declare_topology(channel, settings.document_queue)
        logger.info("Waiting for jobs on %s", settings.document_queue)
        async with queue.iterator() as messages:
            async for message in messages:
                await _process(message, channel, settings.document_queue)


if __name__ == "__main__":
    configure_logging()
    asyncio.run(main())
