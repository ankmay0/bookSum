import secrets

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import RedirectResponse

from app.core.config import get_settings
from app.core.exceptions import NotSignedInError
from app.databases.redis import limit_rate
from app.modules.auth.dependencies import ACCESS_COOKIE, REFRESH_COOKIE, STATE_COOKIE, Auth, CurrentUser, same_site
from app.modules.auth.schemas import Tokens, User
from app.modules.auth.services import SIGN_IN_SECONDS

PATH = "/api/v1/auth"


def limit_sign_ins(request: Request) -> None:
    limit_rate("sign-in", request.client.host if request.client else "", get_settings().sign_ins_per_minute, 60)


router = APIRouter(prefix="/auth", tags=["sign-in"])
public = APIRouter(
    dependencies=[Depends(limit_sign_ins), Depends(same_site)]
)  # the only endpoints without a signed-in user


def set_cookie(response: Response, name: str, value: str, seconds: int, path: str = "/") -> None:
    secure = get_settings().public_url.startswith("https")
    response.set_cookie(name, value, max_age=seconds, path=path, httponly=True, samesite="lax", secure=secure)


def set_tokens(response: Response, tokens: Tokens) -> None:
    set_cookie(response, ACCESS_COOKIE, tokens.access_token, tokens.expires_in)
    set_cookie(response, REFRESH_COOKIE, tokens.refresh_token, tokens.refresh_expires_in, PATH)


@public.get("/login", status_code=302)
def login(auth: Auth) -> RedirectResponse:
    """Go to the Keycloak sign-in page."""
    started = auth.start()
    response = RedirectResponse(started.url, 302)
    set_cookie(response, STATE_COOKIE, started.state, SIGN_IN_SECONDS, PATH)
    return response


@public.get("/callback", status_code=302)
def callback(request: Request, auth: Auth, code: str = "", state: str = "") -> RedirectResponse:
    """Keycloak sends the reader back here."""
    if not secrets.compare_digest(state.encode(), request.cookies.get(STATE_COOKIE, "").encode()) or not state:
        raise NotSignedInError("This sign-in was started in another browser. Please start again.")
    response = RedirectResponse("/", 302)
    set_tokens(response, auth.finish(code, state))
    response.delete_cookie(STATE_COOKIE, path=PATH)
    return response


@public.post("/refresh", status_code=204)
def refresh(request: Request, response: Response, auth: Auth) -> None:
    """A new access token, for as long as the sign-in lasts."""
    if not (token := request.cookies.get(REFRESH_COOKIE)):
        raise NotSignedInError("Please sign in.")
    set_tokens(response, auth.refresh(token))


@public.post("/logout", status_code=204)
def logout(request: Request, response: Response, auth: Auth) -> None:
    if token := request.cookies.get(REFRESH_COOKIE):
        auth.sign_out(token)
    response.delete_cookie(ACCESS_COOKIE, path="/")
    response.delete_cookie(REFRESH_COOKIE, path=PATH)


@router.get("/me")
def me(user: CurrentUser) -> User:
    return user


router.include_router(public)
