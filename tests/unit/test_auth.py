"""Which access tokens are good enough."""

import time
from uuid import uuid4

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from app.core.config import get_settings
from app.core.exceptions import NotSignedInError, UpstreamError
from app.modules.auth.services import AuthService
from app.shared.enums import Role
from tests.fakes import JWKS, token

USER = uuid4()


@pytest.fixture
def auth(monkeypatch):
    monkeypatch.setattr(jwt.PyJWKClient, "fetch_data", lambda self: JWKS)
    return AuthService(get_settings())


def test_a_good_token_names_the_user(auth):
    user = auth.check(token(USER, "user", "offline_access"))
    assert (user.id, user.name, user.roles) == (USER, "reader", [Role.USER])


@pytest.mark.parametrize(
    "changes",
    [
        {"exp": int(time.time()) - 5},
        {"exp": None},
        {"sub": None},
        {"aud": "another-app"},
        {"aud": None},
        {"iss": "http://another.server/realms/booksum"},
        {"iss": None},
        {"key": rsa.generate_private_key(public_exponent=65537, key_size=2048)},  # somebody else's signature
        {"kid": "unknown"},
        {"key": "a shared secret that is long enough for it", "algorithm": "HS256"},
        {"key": None, "algorithm": "none"},
    ],
    ids=lambda changes: "-".join(changes),
)
def test_every_other_token_is_refused(auth, changes):
    with pytest.raises(NotSignedInError):
        auth.check(token(USER, **changes))


@pytest.mark.parametrize("text", ["", "x", "a.b.c"])
def test_nonsense_is_refused(auth, text):
    with pytest.raises(NotSignedInError):
        auth.check(text)


def test_new_keys_are_fetched_when_a_token_names_an_unknown_one(auth, monkeypatch):
    old = {"keys": [{**JWKS["keys"][0], "kid": "old"}]}
    replies = iter([old, JWKS])
    monkeypatch.setattr(jwt.PyJWKClient, "fetch_data", lambda self: next(replies))
    assert auth.check(token(USER)).id == USER


def test_a_silent_sign_in_service_is_not_the_readers_fault(auth, monkeypatch):
    def fail(self):
        raise jwt.PyJWKClientConnectionError("away")

    monkeypatch.setattr(jwt.PyJWKClient, "fetch_data", fail)
    with pytest.raises(UpstreamError):
        auth.check(token(USER))
