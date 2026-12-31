from app.core.exceptions import NotFound


class StudentNotFound(NotFound):
    detail = "Student not found"
