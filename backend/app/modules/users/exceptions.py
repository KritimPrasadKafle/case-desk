from app.core.exceptions import Conflict, NotFound


class EmailAlreadyRegistered(Conflict):
    detail = "Email already registered"


class UserNotFound(NotFound):
    detail = "User not found"
