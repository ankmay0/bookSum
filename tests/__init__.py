"""Tests never touch the real library or Langfuse."""
import os
import tempfile

os.environ["BOOKSUM_DATA"] = tempfile.mkdtemp(prefix="booksum-test-")
os.environ["LANGFUSE_TRACING_ENABLED"] = "false"
