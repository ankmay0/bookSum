"""Stand-ins for Qwen and Keycloak."""

import json
import re
import time
from uuid import UUID

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

from app.core.config import get_settings

CARD = {
    "one_line": "A keeper waits.",
    "ideas": ["She waits for the boats.", "She owns “a golden ship”.", "INVENTED"],
    "diagram": {
        "title": "The wait",
        "kind": "steps",
        "items": [{"label": "Dusk", "detail": "lamps"}, {"label": "Night", "detail": "waiting"}],
    },
    "quotes": ["Never trust the sea at night", "all boats return in the end"],
    "actions": ["Wait.", "Look."],
    "question": "Who waits?",
    "answer": "The keeper.",
}
OVERVIEW = {
    "author": "Nobody Known",
    "paragraph": "It waits. INVENTED. It ends.",
    "ideas": ["One", "Two", "Three", "Four", "INVENTED"],
}


class FakeModel:
    """Takes the place of llm._call. `replies` holds the answer for a task: a text, a dict, an error or a function."""

    def __init__(self, **replies):
        self.replies = {name.replace("_", "-"): reply for name, reply in replies.items()}
        self.calls = []  # (task, prompt, schema)

    def __call__(self, prompt, task, prompt_version, schema):
        self.calls.append((task, prompt, schema))
        reply = self.replies.get(task, getattr(self, task.replace("-", "_"), None))
        if callable(reply):
            reply = reply(prompt)
        if isinstance(reply, Exception):
            raise reply
        return reply if isinstance(reply, str) else json.dumps(reply)

    def prompts(self, task):
        return [prompt for name, prompt, _ in self.calls if name == task]

    def tasks(self):
        return [name for name, _, _ in self.calls]

    summarise_book = "A sea story."
    combine_summaries = "Combined."
    write_answer = "She waits."
    write_card = CARD
    write_overview = OVERVIEW

    def summarise_part(self, prompt):
        return f"note on {prompt[:30]}"

    def condense_text(self, prompt):
        """A quarter of the text."""
        text = prompt.split("words):\n")[1].split("\n\nEND OF TEXT")[0].split()
        return "Waiting\n\n" + " ".join(text[: len(text) // 4])

    def choose_search(self, prompt):
        search = re.findall(r"[\w’' ]+", prompt.strip().splitlines()[-1])
        return {"route": "exact", "parts": [], "page": None, "search": search[-1] if search else ""}

    def check_claims(self, prompt):
        claims = prompt.split("STATEMENTS:\n")[1].split("\n\n")[0].splitlines()
        return {str(i): "no" if "INVENTED" in claim else "yes" for i, claim in enumerate(claims, 1)}


KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
JWKS = {"keys": [{**jwt.algorithms.RSAAlgorithm.to_jwk(KEY.public_key(), as_dict=True), "kid": "test", "use": "sig"}]}


def token(user: UUID, *roles: str, key=KEY, kid="test", algorithm="RS256", **changes) -> str:
    """An access token as Keycloak writes it."""
    settings = get_settings()
    claims = {
        "sub": str(user),
        "preferred_username": "reader",
        "iss": f"{settings.keycloak_public_url}/realms/{settings.keycloak_realm}",
        "aud": settings.token_audience,
        "exp": int(time.time()) + 300,
        "realm_access": {"roles": list(roles) or ["user"]},
        **changes,
    }
    claims = {name: value for name, value in claims.items() if value is not None}
    return jwt.encode(claims, key, algorithm=algorithm, headers={"kid": kid})
