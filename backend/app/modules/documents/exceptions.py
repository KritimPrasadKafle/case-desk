from app.core.exceptions import PayloadTooLarge, Unprocessable, UnsupportedMediaType


class UnsupportedFileType(UnsupportedMediaType):
    detail = "Only PDF, JPEG and PNG files are accepted"


class ContentDoesNotMatchType(UnsupportedMediaType):
    detail = "File content does not match its type"


class FileTooLarge(PayloadTooLarge):
    detail = "File is too large"


class EmptyFile(Unprocessable):
    detail = "File is empty"
