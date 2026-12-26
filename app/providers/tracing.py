"""Langfuse tracing. Without its keys and its address the app works untraced, and nothing is sent anywhere."""

import logging
import os
import re
from collections.abc import Callable
from functools import wraps
from typing import Any

from langfuse import Langfuse, get_client, observe

from app.core.config import get_settings

_PERSONAL = (
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), "[email]"),
    (re.compile(r"(?<!\w)\+?\d{1,3}?[ .-]?\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}(?!\w)"), "[phone]"),
)


def mask(data: Any, **_: Any) -> Any:  # noqa: ANN401 (Langfuse sends every kind of value)
    """Email addresses and phone numbers never reach Langfuse."""
    if isinstance(data, str):
        for pattern, name in _PERSONAL:
            data = pattern.sub(name, data)
        return data
    if isinstance(data, dict):
        return {key: mask(value) for key, value in data.items()}
    if isinstance(data, list | tuple):
        return [mask(value) for value in data]
    return data


def setup_langfuse() -> None:
    settings = get_settings()
    if not (settings.langfuse_public_key and settings.langfuse_secret_key and settings.langfuse_base_url):
        # must be said out loud: left to itself, Langfuse sends book texts to its own cloud
        os.environ["LANGFUSE_TRACING_ENABLED"] = "false"
        logging.getLogger("langfuse").setLevel(logging.CRITICAL)  # no "missing key" line for every question
        return
    Langfuse(
        public_key=settings.langfuse_public_key,
        secret_key=settings.langfuse_secret_key.get_secret_value(),
        base_url=settings.langfuse_base_url,
        environment=settings.environment,
        mask=mask,
        timeout=10,
    )


def traced[**P, R](node: Callable[P, R]) -> Callable[P, R]:
    """Record one step with the size of what it made. LangGraph's own callback would log the whole book per step."""

    @observe(name=node.__name__.replace("_", "-"), capture_input=False, capture_output=False)
    @wraps(node)
    def step(*args: P.args, **kwargs: P.kwargs) -> R:
        result = node(*args, **kwargs)
        sizes = (
            {key: f"{len(value)} items" for key, value in result.items() if isinstance(value, list)}
            if isinstance(result, dict)
            else {}
        )
        get_client().update_current_span(output=sizes or "saved")
        return result

    return step
