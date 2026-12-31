"""Application errors. Services raise these; they know nothing about HTTP
beyond a status code. One handler in app/api/errors.py turns them into
responses, so routes contain no error-formatting code."""


class AppError(Exception):
    status_code = 500
    detail = "Internal error"
    headers: dict[str, str] | None = None

    def __init__(self, detail: str | None = None) -> None:
        if detail is not None:
            self.detail = detail
        super().__init__(self.detail)


class Unauthenticated(AppError):
    status_code = 401
    detail = "Not authenticated"
    headers = {"WWW-Authenticate": "Bearer"}


class Forbidden(AppError):
    status_code = 403
    detail = "Not allowed"


class NotFound(AppError):
    status_code = 404
    detail = "Not found"


class Conflict(AppError):
    status_code = 409
    detail = "Conflict"


class PayloadTooLarge(AppError):
    status_code = 413
    detail = "Payload too large"


class UnsupportedMediaType(AppError):
    status_code = 415
    detail = "Unsupported media type"


class Unprocessable(AppError):
    status_code = 422
    detail = "Unprocessable"
