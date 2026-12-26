import json

import httpx
import pytest

from app.core.exceptions import AppError
from app.providers import llm
from app.providers.tracing import mask


@pytest.fixture
def server(monkeypatch):
    """A stand-in for the model server. Set `replies`; the requests end up in `sent`."""

    class Server:
        replies: list = []
        sent: list = []

        def post(self, url, json, timeout):
            self.sent.append(json)
            reply = self.replies.pop(0)
            if isinstance(reply, Exception):
                raise reply
            status, body = reply
            return httpx.Response(status, json=body, request=httpx.Request("POST", url))

    found = Server()
    found.replies, found.sent = [], []
    monkeypatch.setattr(llm.httpx, "post", found.post)
    monkeypatch.setattr(llm.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(llm, "_check_budget", lambda most: None)
    monkeypatch.setattr(llm, "_count", lambda name, amount: None)
    return found


def says(content, finish_reason="stop"):
    return 200, {"choices": [{"message": {"content": content}, "finish_reason": finish_reason}]}


def test_strips_headings_bold_italics_code_and_extra_blank_lines():
    raw = "## Summary of *The Lighthouse Ledger*\n\n**What it is**\n\nA __short__ tale with `code` and *care*.\n\n\n\nEnd."
    clean = "Summary of The Lighthouse Ledger\n\nWhat it is\n\nA short tale with code and care.\n\nEnd."
    assert llm.plain_text(raw) == clean


def test_leaves_plain_text_and_arithmetic_alone():
    assert llm.plain_text("2 * 3 = 6\n\nPlain text.") == "2 * 3 = 6\n\nPlain text."


def test_sends_the_prompt_and_cleans_the_answer(server):
    server.replies = [says("**Tidy** answer.")]
    assert llm.ask("Hello", "test") == "Tidy answer."
    assert server.sent[0]["messages"][-1] == {"role": "user", "content": "Hello"}


def test_a_schema_gives_parsed_json(server):
    server.replies = [says('{"page": 4}')]
    assert llm.ask_json("Hello", "test", {"type": "object"}) == {"page": 4}
    assert server.sent[0]["response_format"]["json_schema"]["schema"] == {"type": "object"}


@pytest.mark.parametrize("reply", [says(None), says("  "), says("Half an ans", "length")])
def test_empty_or_cut_off_answers_are_errors(server, reply):
    server.replies = [reply]
    with pytest.raises(llm.LLMError, match="did not finish"):
        llm.ask("Hello", "test")


def test_broken_json_is_an_error(server):
    server.replies = [says(json.dumps({"page": 4})[:-1])]
    with pytest.raises(llm.LLMError, match="did not finish"):
        llm.ask_json("Hello", "test", {"type": "object"})


def test_a_busy_server_is_asked_again(server):
    server.replies = [(503, {}), httpx.ConnectError("away"), says("Here.")]
    assert llm.ask("Hello", "test") == "Here."


@pytest.mark.parametrize(
    ("replies", "calls"),
    [
        ([httpx.ConnectError("away")] * 3, 3),
        ([httpx.ReadTimeout("slow")], 1),  # asking again would only make a busy model busier
        ([(400, {})], 1),
        ([(200, {"unexpected": 1})], 1),
    ],
)
def test_a_server_that_fails_is_reported_plainly(server, replies, calls):
    server.replies = replies
    with pytest.raises(AppError, match="did not answer"):
        llm.ask("Hello", "test")
    assert len(server.sent) == calls


def test_personal_details_never_reach_langfuse():
    sent = {"messages": [{"content": "Write to ann.lee@example.org or call +1 555 123 4567 about page 12."}]}
    assert mask(sent) == {"messages": [{"content": "Write to [email] or call [phone] about page 12."}]}
