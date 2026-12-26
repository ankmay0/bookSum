"""Sign-in with Keycloak (the OpenID Connect code flow with PKCE), and checking the tokens it gives."""

import base64
import hashlib
import secrets
from functools import lru_cache
from urllib.parse import urlencode

import httpx
import jwt

from app.core.config import Settings, get_settings
from app.core.exceptions import NotSignedInError, UpstreamError
from app.databases.redis import get_cache
from app.modules.auth.schemas import SignIn, Tokens, User
from app.shared.enums import Role

ALGORITHMS = ["RS256"]
SIGN_IN_SECONDS = 600


class AuthService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        path = f"/realms/{settings.keycloak_realm}"
        self.issuer = settings.keycloak_public_url + path
        self.server = settings.keycloak_url + path + "/protocol/openid-connect"
        self.redirect_uri = settings.public_url + "/api/v1/auth/callback"
        # keeps the keys for an hour, and fetches them again when a token names an unknown one
        self.keys = jwt.PyJWKClient(self.server + "/certs", lifespan=3600, timeout=10)

    def check(self, token: str) -> User:
        """The user, when signature, issuer, audience and expiry are all right."""
        try:
            key = self.keys.get_signing_key_from_jwt(token).key
            claims = jwt.decode(
                token,
                key,
                algorithms=ALGORITHMS,
                audience=self.settings.token_audience,
                issuer=self.issuer,
                options={"require": ["exp", "iss", "aud", "sub"]},
            )
        except jwt.PyJWKClientConnectionError as exc:
            raise UpstreamError("The sign-in service did not answer. Please try again.") from exc
        except jwt.PyJWTError as exc:
            raise NotSignedInError("Please sign in.") from exc
        roles = claims.get("realm_access", {}).get("roles", [])
        return User(
            id=claims["sub"], name=claims.get("preferred_username", ""), roles=[role for role in Role if role in roles]
        )

    def start(self) -> SignIn:
        state, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(64)
        get_cache().set(f"sign-in:{state}", verifier, ex=SIGN_IN_SECONDS)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        query = {
            "client_id": self.settings.keycloak_client,
            "redirect_uri": self.redirect_uri,
            "response_type": "code",
            "scope": "openid",
            "state": state,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
        }
        return SignIn(url=f"{self.issuer}/protocol/openid-connect/auth?{urlencode(query)}", state=state)

    def finish(self, code: str, state: str) -> Tokens:
        """Each sign-in can be finished once."""
        verifier = get_cache().getdel(f"sign-in:{state}")
        if not verifier:
            raise NotSignedInError("This sign-in has expired. Please start again.")
        tokens = self._tokens(
            grant_type="authorization_code", code=code, redirect_uri=self.redirect_uri, code_verifier=str(verifier)
        )
        self.check(tokens.access_token)
        return tokens

    def refresh(self, refresh_token: str) -> Tokens:
        return self._tokens(grant_type="refresh_token", refresh_token=refresh_token)

    def sign_out(self, refresh_token: str) -> None:
        self._post("/logout", refresh_token=refresh_token)

    def _tokens(self, **fields: str) -> Tokens:
        reply = self._post("/token", **fields)
        if reply.is_client_error:
            raise NotSignedInError("Please sign in.")
        return Tokens.model_validate(reply.json())

    def _post(self, path: str, **fields: str) -> httpx.Response:
        secret = self.settings.keycloak_client_secret.get_secret_value()
        form = {"client_id": self.settings.keycloak_client, "client_secret": secret, **fields}
        try:
            reply = httpx.post(self.server + path, data=form, timeout=10)
        except httpx.HTTPError as exc:
            raise UpstreamError("The sign-in service did not answer. Please try again.") from exc
        if reply.is_server_error:
            raise UpstreamError("The sign-in service did not answer. Please try again.")
        return reply


@lru_cache
def get_auth_service() -> AuthService:
    return AuthService(get_settings())
