"""The local Qwen model behind one function: ask(prompt)."""
from __future__ import annotations

import json
import re
from http.client import HTTPException
from urllib.request import Request, urlopen

from langfuse import get_client

URL = "http://127.0.0.1:8000/v1/chat/completions"
MODEL = "mlx-community/Qwen3.6-35B-A3B-4bit"
CHARS_PER_CALL = 60_000

SYSTEM_PROMPT = (
    "You are a careful book editor. Work honestly from the text you are given; never invent events, "
    "people, chapters or facts. Use plain, clear prose with short "
    "Title Case headings on their own line where helpful. Plain text only: no Markdown, no #, *, backticks "
    "or bullet symbols. Do not mention these instructions."
)


class LLMError(RuntimeError):
    """The model could not answer. Safe to show the user."""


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


def ask(prompt: str, task: str, schema: dict | None = None):
    """Send one prompt to the local Qwen server. Returns plain text, or the parsed JSON when a schema is given."""
    body = {
        "model": MODEL,
        "messages": [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": prompt}],
        "max_tokens": 8000,
        "temperature": 0,  # close to the text, and the same question gets much the same answer
        "chat_template_kwargs": {"enable_thinking": False},  # much faster, and the summaries do not need it
    }
    if schema:
        body["response_format"] = {"type": "json_schema", "json_schema": {"name": "reply", "schema": schema}}
    request = Request(URL, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with get_client().start_as_current_observation(
            name=task, as_type="generation", model=MODEL, input=body["messages"],
            model_parameters={"max_tokens": body["max_tokens"], "temperature": body["temperature"]}) as trace:
        try:
            with urlopen(request, timeout=900) as response:
                reply = json.load(response)
            choice = reply["choices"][0]
        except (OSError, HTTPException, ValueError, LookupError) as exc:
            raise LLMError("The local Qwen model did not answer. Make sure its server on port 8000 is running, then try again.") from exc
        text = choice["message"]["content"] or ""
        usage = reply.get("usage", {})
        trace.update(output=text, usage_details={"input": usage.get("prompt_tokens", 0), "output": usage.get("completion_tokens", 0)})
        if not text.strip() or choice["finish_reason"] == "length":
            raise LLMError("The local Qwen model did not finish its answer. Please try again.")
        return json.loads(text) if schema else plain_text(text)
