"""Message publishing behind one interface: in-memory for development and
tests, RabbitMQ for deployed environments.

Queue layout for a topic such as `documents.uploaded`:

    documents.uploaded        the work queue
    documents.uploaded.retry  failed messages wait here, then return to the work queue
    documents.uploaded.dead   messages that failed too many times, kept for a person to inspect
"""

import json
from functools import lru_cache
from typing import Protocol

from app.core.config import get_settings

RETRY_DELAY_MS = 15_000
ATTEMPT_HEADER = "x-attempt"


def retry_queue(queue: str) -> str:
    return f"{queue}.retry"


def dead_queue(queue: str) -> str:
    return f"{queue}.dead"


async def declare_topology(channel, queue: str):
    """Declare the work, retry and dead-letter queues. The publisher and the
    worker must declare a queue with identical arguments, so both call this."""
    await channel.declare_queue(dead_queue(queue), durable=True)
    await channel.declare_queue(
        retry_queue(queue),
        durable=True,
        arguments={
            # After the delay, RabbitMQ moves the message back to the work queue.
            "x-message-ttl": RETRY_DELAY_MS,
            "x-dead-letter-exchange": "",
            "x-dead-letter-routing-key": queue,
        },
    )
    return await channel.declare_queue(
        queue,
        durable=True,
        arguments={
            # A message the worker rejects goes to the dead-letter queue.
            "x-dead-letter-exchange": "",
            "x-dead-letter-routing-key": dead_queue(queue),
        },
    )


class Publisher(Protocol):
    async def publish(self, queue: str, message: dict) -> None: ...


class InMemoryPublisher:
    def __init__(self) -> None:
        self.messages: list[tuple[str, dict]] = []

    async def publish(self, queue: str, message: dict) -> None:
        self.messages.append((queue, message))


class RabbitMQPublisher:
    def __init__(self, url: str) -> None:
        self._url = url
        self._connection = None

    async def publish(self, queue: str, message: dict) -> None:
        import aio_pika

        if self._connection is None or self._connection.is_closed:
            self._connection = await aio_pika.connect_robust(self._url)
        channel = await self._connection.channel()
        try:
            await declare_topology(channel, queue)
            await channel.default_exchange.publish(
                aio_pika.Message(
                    body=json.dumps(message).encode(),
                    content_type="application/json",
                    delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
                    headers={ATTEMPT_HEADER: 1},
                ),
                routing_key=queue,
            )
        finally:
            await channel.close()


@lru_cache
def get_publisher() -> Publisher:
    settings = get_settings()
    if settings.queue_backend == "rabbitmq":
        return RabbitMQPublisher(settings.rabbitmq_url)
    return InMemoryPublisher()
