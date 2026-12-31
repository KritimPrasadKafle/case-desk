from pydantic import EmailStr, Field

from app.core.schemas import AppModel


class RegisterOrganisation(AppModel):
    organisation_name: str = Field(min_length=2, max_length=200)
    full_name: str = Field(min_length=1, max_length=200)
    email: EmailStr
    password: str = Field(min_length=10, max_length=200)


class Login(AppModel):
    email: EmailStr
    password: str


class Token(AppModel):
    access_token: str
    token_type: str = "bearer"  # noqa: S105  (a token type, not a secret)
