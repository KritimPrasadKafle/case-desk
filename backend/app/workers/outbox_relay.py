"""Outbox relay: publishes pending outbox rows to the message broker.

Run with:  python -m app.workers.outbox_relay
"""

import asyncio
import logging

from app.core.logging import configure_logging
from app.core.queue import get_publisher
from app.modules.outbox.service import relay_once



import app.models  # noqa: F401  (registers every table; a worker starts without the API)

logger = logging.getLogger("casedesk.outbox")

POLL_SECONDS = 1.0


async def main() -> None:
    publisher = get_publisher()
    logger.info("Outbox relay started")
    while True:
        try:
            published = await relay_once(publisher)
        except Exception:
            logger.exception("Relay pass failed")
            published = 0
        # Keep draining while there is a backlog; otherwise wait before polling again.
        if published == 0:
            await asyncio.sleep(POLL_SECONDS)


if __name__ == "__main__":
    configure_logging()
    asyncio.run(main())
