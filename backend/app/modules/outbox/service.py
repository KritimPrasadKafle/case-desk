import logging
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import SessionLocal
from app.core.queue import Publisher
from app.modules.outbox.models import OutboxEvent

logger = logging.getLogger("casedesk.outbox")


async def enqueue(session: AsyncSession, topic: str, payload: dict[str, Any]) -> OutboxEvent:
    """Record a message to publish. It joins the caller's transaction: if the
    request rolls back, the message is never sent."""
    event = OutboxEvent(id=uuid.uuid4(), topic=topic, payload=payload)
    session.add(event)
    return event


async def relay_once(publisher: Publisher, batch_size: int = 50) -> int:
    """Publish one batch of pending events. Returns how many were published.

    `FOR UPDATE SKIP LOCKED` lets several relays run side by side without
    publishing the same row twice: each one locks its own batch and skips rows
    another relay is holding.

    Delivery is at-least-once. If the process dies after publishing but before
    the commit, the row stays pending and is published again. Consumers are
    written to tolerate that (they check state before acting).
    """
    published = 0
    async with SessionLocal() as session, session.begin():
        events = (
            (
                await session.execute(
                    select(OutboxEvent)
                    .where(OutboxEvent.published_at.is_(None))
                    .order_by(OutboxEvent.created_at)
                    .limit(batch_size)
                    .with_for_update(skip_locked=True)
                )
            )
            .scalars()
            .all()
        )
        for event in events:
            try:
                await publisher.publish(event.topic, {**event.payload, "event_id": str(event.id)})
            except Exception as exc:  # noqa: BLE001  (any broker failure: keep the row, try later)
                event.attempts += 1
                event.last_error = str(exc)[:500]
                logger.warning("Publishing outbox event %s failed: %s", event.id, exc)
                continue
            event.attempts += 1
            event.published_at = datetime.now(UTC)
            published += 1
    return published
