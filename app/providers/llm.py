"""The language model behind one function: ask(prompt). Any OpenAI-compatible server works; here it is a local Qwen."""

import json
import re
import time
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import Any

import httpx
from langfuse import get_client

from app.core.config import get_settings
from app.core.exceptions import TooManyRequestsError, UpstreamError
from app.databases.redis import get_cache

CHARS_PER_CALL = 60_000
MAX_REPLY_TOKENS = 8000
TRIES = 3

SYSTEM_PROMPT = (
    "You are a careful book editor. Work honestly from the text you are given; never invent events, "
    "people, chapters or facts. Use plain, clear prose with short "
    "Title Case headings on their own line where helpful. Plain text only: no Markdown, no #, *, backticks "
    "or bullet symbols. Do not mention these instructions."
)

current_user: ContextVar[str] = ContextVar("current_user", default="")  # whose daily tokens a call uses


class LLMError(UpstreamError):
    """The model could not answer."""

    code = "model_failed"


_MARKDOWN = (
    (re.compile(r"^#{1,6}\s+", re.M), ""),
    (re.compile(r"\*\*([^*\n]+)\*\*"), r"\1"),
    (re.compile(r"__([^_\n]+)__"), r"\1"),
    (re.compile(r"(^|\s)\*([^*\n]+)\*(?=\s|[.,;:!?]|$)"), r"\1\2"),
    (re.compile(r"`([^`\n]+)`"), r"\1"),
    (re.compile(r"\n{3,}"), "\n\n"),
)


def plain_text(text: str) -> str:
    """Strip stray Markdown markers the models add despite instructions."""
    for pattern, replacement in _MARKDOWN:
        text = pattern.sub(replacement, text)
    return text.strip()


def ask(prompt: str, task: str, prompt_version: str = "1") -> str:
    """Send one prompt to the model. Returns plain text."""
    return plain_text(_call(prompt, task, prompt_version, None))


def ask_json(prompt: str, task: str, schema: dict[str, Any], prompt_version: str = "1") -> dict[str, Any]:
    """The same, but the model can only reply with JSON that fits the schema."""
    try:
        return json.loads(_call(prompt, task, prompt_version, schema))
    except ValueError as exc:
        raise LLMError("The model did not finish its answer. Please try again.") from exc


def _call(prompt: str, task: str, prompt_version: str, schema: dict[str, Any] | None) -> str:
    settings = get_settings()
    _check_budget(settings.tokens_per_day)
    messages = [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": prompt}]
    body: dict[str, Any] = {
        "model": settings.llm_model,
        "messages": messages,
        "max_tokens": MAX_REPLY_TOKENS,
        "temperature": 0,  # close to the text, and the same question gets much the same answer
        "chat_template_kwargs": {"enable_thinking": False},  # much faster, and the summaries do not need it
    }
    if schema:
        body["response_format"] = {"type": "json_schema", "json_schema": {"name": "reply", "schema": schema}}
    with get_client().start_as_current_observation(
        name=task,
        as_type="generation",
        model=settings.llm_model,
        input=messages,
        model_parameters={"max_tokens": MAX_REPLY_TOKENS, "temperature": 0},
        metadata={"prompt_version": prompt_version},
    ) as trace:
        try:
            reply = _post(settings.llm_url, body, settings.llm_timeout).json()
            choice = reply["choices"][0]
            text = choice["message"]["content"] or ""
        except (httpx.HTTPError, ValueError, LookupError) as exc:
            _count("llm:failures", 1)
            raise LLMError("The Qwen model did not answer. Make sure its server is running, then try again.") from exc
        usage = reply.get("usage") or {}
        sent, received = usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0)
        trace.update(output=text, usage_details={"input": sent, "output": received})
        _count(f"tokens:{current_user.get()}", sent + received)
        _count("tokens", sent + received)
        if not text.strip() or choice["finish_reason"] == "length":
            raise LLMError("The Qwen model did not finish its answer. Please try again.")
        return text


def _post(url: str, body: dict[str, Any], timeout: float) -> httpx.Response:
    """Tries again when the server is busy or unreachable, and waits longer each time. A slow answer is not repeated."""
    for attempt in range(1, TRIES + 1):
        try:
            return httpx.post(url, json=body, timeout=httpx.Timeout(timeout, connect=10)).raise_for_status()
        except (httpx.ConnectError, httpx.HTTPStatusError) as exc:
            if attempt == TRIES or (isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code < 500):
                raise
            time.sleep(2**attempt)
    raise AssertionError("unreachable")


def _today(name: str) -> str:
    return f"{name}:{datetime.now(UTC):%Y-%m-%d}"


def _count(name: str, amount: int) -> None:
    with get_cache().pipeline() as pipe:
        pipe.incrby(_today(name), amount)
        pipe.expire(_today(name), 2 * 86_400)
        pipe.execute()


def _check_budget(most: int) -> None:
    if int(get_cache().get(_today(f"tokens:{current_user.get()}")) or 0) >= most:
        raise TooManyRequestsError("You reached today's limit for the model. It starts again at midnight UTC.")


def usage_today() -> dict[str, int]:
    """For the metrics: tokens used and calls that failed today, by everybody."""
    return {
        name: int(get_cache().get(_today(key)) or 0)
        for name, key in (("tokens", "tokens"), ("failures", "llm:failures"))
    }
