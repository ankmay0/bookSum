"""Langfuse tracing. Reads the LANGFUSE_* environment variables; without them the app works untraced."""
import logging
import os
from functools import wraps

from langfuse import get_client, observe

if not os.environ.get("LANGFUSE_PUBLIC_KEY"):
    logging.getLogger("langfuse").setLevel(logging.CRITICAL)  # no "missing key" line for every question


def traced(node):
    """Record one build step with the size of what it made. LangGraph's own callback would log the whole book per step."""
    @observe(name=node.__name__.replace("_", "-"), capture_input=False, capture_output=False)
    @wraps(node)
    def step(state):
        result = node(state)
        sizes = {key: f"{len(value)} items" for key, value in result.items() if isinstance(value, list)}
        get_client().update_current_span(output=sizes or "saved")
        return result
    return step
