"""Book texts must never leave for Langfuse's own cloud because a setting is missing."""

import os
import subprocess
import sys

import pytest

CHECK = """
from app.providers.tracing import setup_langfuse
from langfuse import get_client
setup_langfuse()
client = get_client()
print(client._tracing_enabled, client._base_url, flush=True)
"""


@pytest.mark.parametrize(
    ("key", "address", "expected"),
    [
        ("", "", "False"),
        ("test-key", "", "False"),
        ("test-key", "http://127.0.0.1:1", "True http://127.0.0.1:1"),
    ],
)
def test_traces_go_only_to_the_chosen_address(key, address, expected):
    env = os.environ | {"LANGFUSE_PUBLIC_KEY": key, "LANGFUSE_SECRET_KEY": key, "LANGFUSE_BASE_URL": address}
    env.pop("LANGFUSE_TRACING_ENABLED")
    result = subprocess.run([sys.executable, "-c", CHECK], env=env, capture_output=True, text=True, timeout=60)
    assert result.stdout.startswith(expected), result.stderr
