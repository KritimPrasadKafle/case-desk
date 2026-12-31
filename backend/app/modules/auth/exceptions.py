from app.core.exceptions import Forbidden, Unauthenticated


class InvalidCredentials(Unauthenticated):
    detail = "Incorrect email or password"


class RegistrationClosed(Forbidden):
    detail = "Registration is closed"


class InsufficientRole(Forbidden):
    detail = "Insufficient role"
