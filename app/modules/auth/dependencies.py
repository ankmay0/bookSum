"""Who is asking. Every private endpoint takes CurrentUser or AdminUser."""

from typing import Annotated

from fastapi import Depends, Request

from app.core.config import get_settings
from app.core.exceptions import NotAllowedError, NotSignedInError
from app.modules.auth.schemas import User
from app.modules.auth.services import AuthService, get_auth_service
from app.shared.enums import Role

ACCESS_COOKIE, REFRESH_COOKIE, STATE_COOKIE = "booksum_access", "booksum_refresh", "booksum_state"
Auth = Annotated[AuthService, Depends(get_auth_service)]


def same_site(request: Request) -> None:
    """Another website cannot use the reader's cookies to change something."""
    origin = request.headers.get("origin")
    if request.method not in ("GET", "HEAD") and origin and origin != get_settings().public_url:
        raise NotAllowedError("This request came from another website.")


def get_current_user(request: Request, auth: Auth) -> User:
    kind, _, token = request.headers.get("authorization", "").partition(" ")
    if kind.lower() != "bearer":
        token = request.cookies.get(ACCESS_COOKIE, "")
        same_site(request)
    if not token:
        raise NotSignedInError("Please sign in.")
    user = auth.check(token)
    if Role.USER not in user.roles and Role.ADMIN not in user.roles:
        raise NotAllowedError("This account has no access to bookSum.")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def get_admin(user: CurrentUser) -> User:
    if Role.ADMIN not in user.roles:
        raise NotAllowedError("Only an administrator can do this.")
    return user


AdminUser = Annotated[User, Depends(get_admin)]
