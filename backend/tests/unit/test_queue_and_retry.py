"""Retry policy, queue names and the in-memory publisher."""

from app.core.queue import InMemoryPublisher, dead_queue, retry_queue
from app.workers.document_worker import MAX_ATTEMPTS, should_retry


def test_a_failed_message_is_retried_until_its_attempts_run_out():
    assert [should_retry(attempt) for attempt in range(1, MAX_ATTEMPTS + 2)] == [
        True,
        True,
        False,
        False,
    ]


def test_retry_and_dead_letter_queue_names_derive_from_the_work_queue():
    assert retry_queue("documents.uploaded") == "documents.uploaded.retry"
    assert dead_queue("documents.uploaded") == "documents.uploaded.dead"


async def test_the_in_memory_publisher_keeps_what_it_was_given():
    publisher = InMemoryPublisher()
    await publisher.publish("documents.uploaded", {"document_id": "1"})
    assert publisher.messages == [("documents.uploaded", {"document_id": "1"})]
