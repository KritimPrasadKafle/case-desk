"""The path from an upload to the background worker: outbox row, relay,
and an idempotent handler."""


import os
import subprocess
import sys
import uuid

from sqlalchemy import func, select, text

from app.core.config import get_settings
from app.core.db import SessionLocal, set_tenant
from app.core.queue import InMemoryPublisher
from app.modules.outbox.models import OutboxEvent
from app.modules.outbox.service import relay_once
from app.workers.document_worker import handle_document_uploaded

PDF = b"%PDF-1.4\noutbox test\n"


async def _upload(org) -> dict:
    case = await org.add_case()
    r = await org.client.post(
        f"/cases/{case['id']}/documents",
        headers=org.headers,
        files={"file": ("a.pdf", PDF, "application/pdf")},
    )
    assert r.status_code == 201, r.text
    return r.json()


async def _outbox_rows(document_id: str) -> list[OutboxEvent]:
    async with SessionLocal() as session:
        result = await session.execute(
            select(OutboxEvent).where(OutboxEvent.payload["document_id"].astext == document_id)
        )
        return list(result.scalars())


async def _drain(publisher) -> None:
    while await relay_once(publisher):
        pass


class _BrokenPublisher:
    async def publish(self, queue: str, message: dict) -> None:
        raise ConnectionError("broker is down")


# --- outbox ------------------------------------------------------------------


async def test_upload_writes_one_pending_outbox_event(org_a):
    doc = await _upload(org_a)
    rows = await _outbox_rows(doc["id"])
    assert len(rows) == 1
    assert rows[0].topic == get_settings().document_queue
    assert rows[0].published_at is None
    assert rows[0].payload == {"document_id": doc["id"], "organisation_id": org_a.id}


async def test_rejected_upload_leaves_no_outbox_event(org_a):
    case = await org_a.add_case()
    async with SessionLocal() as session:
        before = (await session.execute(select(func.count()).select_from(OutboxEvent))).scalar_one()
    r = await org_a.client.post(
        f"/cases/{case['id']}/documents",
        headers=org_a.headers,
        files={"file": ("a.png", PDF, "image/png")},  # content does not match the type
    )
    assert r.status_code == 415
    async with SessionLocal() as session:
        after = (await session.execute(select(func.count()).select_from(OutboxEvent))).scalar_one()
    assert after == before


async def test_relay_publishes_a_pending_event_exactly_once(org_a):
    doc = await _upload(org_a)
    publisher = InMemoryPublisher()

    await _drain(publisher)
    mine = [m for _, m in publisher.messages if m["document_id"] == doc["id"]]
    assert len(mine) == 1
    row = (await _outbox_rows(doc["id"]))[0]
    assert mine[0] == {
        "document_id": doc["id"],
        "organisation_id": org_a.id,
        "event_id": str(row.id),
    }
    assert row.published_at is not None

    # A second pass finds nothing left to send.
    again = InMemoryPublisher()
    await _drain(again)
    assert [m for _, m in again.messages if m["document_id"] == doc["id"]] == []


async def test_relay_keeps_an_event_pending_when_the_broker_fails(org_a):
    doc = await _upload(org_a)

    assert await relay_once(_BrokenPublisher()) == 0
    row = (await _outbox_rows(doc["id"]))[0]
    assert row.published_at is None
    assert row.attempts >= 1
    assert "broker is down" in row.last_error

    # Once the broker is back, the same event goes out.
    publisher = InMemoryPublisher()
    await _drain(publisher)
    assert any(m["document_id"] == doc["id"] for _, m in publisher.messages)


# --- worker ------------------------------------------------------------------


async def _audit_actions(org, document_id: str) -> list[str]:
    async with SessionLocal() as session:
        await set_tenant(session, org.id)
        result = await session.execute(
            text("select action from audit_events where entity_id = :id order by created_at, id"),
            {"id": uuid.UUID(document_id)},
        )
        return [r[0] for r in result]


async def test_worker_marks_a_document_as_processing_and_records_it(org_a):
    doc = await _upload(org_a)

    assert await handle_document_uploaded(uuid.UUID(doc["id"]), uuid.UUID(org_a.id)) is True

    listed = await org_a.client.get(f"/cases/{doc['case_id']}/documents", headers=org_a.headers)
    assert listed.json()[0]["status"] == "processing"
    assert await _audit_actions(org_a, doc["id"]) == [
        "document.uploaded",
        "document.processing_started",
    ]


async def test_worker_does_nothing_when_the_same_message_arrives_twice(org_a):
    doc = await _upload(org_a)
    args = (uuid.UUID(doc["id"]), uuid.UUID(org_a.id))

    assert await handle_document_uploaded(*args) is True
    assert await handle_document_uploaded(*args) is False

    assert (await _audit_actions(org_a, doc["id"])).count("document.processing_started") == 1


async def test_worker_ignores_an_unknown_document(org_a):
    assert await handle_document_uploaded(uuid.uuid4(), uuid.UUID(org_a.id)) is False


async def test_worker_cannot_touch_a_document_under_the_wrong_tenant(org_a, org_b):
    """A message naming firm B for firm A's document finds nothing: the worker
    is bound by row-level security like everything else."""
    doc = await _upload(org_a)

    assert await handle_document_uploaded(uuid.UUID(doc["id"]), uuid.UUID(org_b.id)) is False

    listed = await org_a.client.get(f"/cases/{doc['case_id']}/documents", headers=org_a.headers)
    assert listed.json()[0]["status"] == "uploaded"


# --- the worker as its own process ---------------------------------------------

_RUN_HANDLER = """
import asyncio, sys, uuid
import app.workers.document_worker as worker

done = asyncio.run(
    worker.handle_document_uploaded(uuid.UUID(sys.argv[1]), uuid.UUID(sys.argv[2]))
)
sys.exit(0 if done else 1)
"""


async def test_worker_handles_a_document_when_started_as_its_own_process(org_a):
    """In production the worker starts without the API, so nothing has imported
    the other modules' tables. The in-process tests above cannot see that: the
    test client has already loaded every model."""
    doc = await _upload(org_a)

    result = subprocess.run(  # noqa: S603
        [sys.executable, "-c", _RUN_HANDLER, doc["id"], org_a.id],
        capture_output=True,
        text=True,
        env=os.environ.copy(),
    )
    assert result.returncode == 0, result.stderr[-2000:]

    listed = await org_a.client.get(f"/cases/{doc['case_id']}/documents", headers=org_a.headers)
    assert listed.json()[0]["status"] == "processing"