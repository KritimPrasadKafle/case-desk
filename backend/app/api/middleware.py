import logging
import re
import time
import uuid

from fastapi import FastAPI, Request

from app.core.logging import request_id_var

logger = logging.getLogger("casedesk.http")

REQUEST_ID_HEADER = "X-Request-ID"
# A caller-supplied ID is echoed into logs and a response header, so only a
# plain, bounded token is accepted.
_SAFE_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


def add_middleware(app: FastAPI) -> None:
    @app.middleware("http")
    async def request_context(request: Request, call_next):
        supplied = request.headers.get(REQUEST_ID_HEADER, "")
        request_id = supplied if _SAFE_ID.match(supplied) else uuid.uuid4().hex
        token = request_id_var.set(request_id)
        started = time.perf_counter()
        try:
            response = await call_next(request)
            response.headers[REQUEST_ID_HEADER] = request_id
            # Path only, never the query string or body: those can hold personal data.
            logger.info(
                "%s %s -> %s in %.0f ms",
                request.method,
                request.url.path,
                response.status_code,
                (time.perf_counter() - started) * 1000,
            )
            return response
        finally:
            request_id_var.reset(token)
