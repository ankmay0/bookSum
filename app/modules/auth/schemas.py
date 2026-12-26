from uuid import UUID

from pydantic import BaseModel

from app.shared.enums import Role


class User(BaseModel):
    """Who sent the request, as Keycloak says."""

    id: UUID
    name: str
    roles: list[Role]


class Tokens(BaseModel):
    """What Keycloak returns. It stays in cookies that scripts in the page cannot read."""

    access_token: str
    expires_in: int
    refresh_token: str
    refresh_expires_in: int


class SignIn(BaseModel):
    """A sign-in that has started: where to send the browser, and what to check when it comes back."""

    url: str
    state: str
