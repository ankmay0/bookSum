import io
import json
import unittest
from unittest.mock import patch

import llm


class PlainTextTests(unittest.TestCase):
    def test_strips_headings_bold_italics_code_and_extra_blank_lines(self):
        raw = ("## Summary of *The Lighthouse Ledger*\n\n**What it is**\n\n"
               "A __short__ tale with `code` and *care*.\n\n\n\nEnd.")
        self.assertEqual(
            llm.plain_text(raw),
            "Summary of The Lighthouse Ledger\n\nWhat it is\n\nA short tale with code and care.\n\nEnd.",
        )

    def test_leaves_plain_text_and_arithmetic_alone(self):
        self.assertEqual(llm.plain_text("2 * 3 = 6\n\nPlain text."), "2 * 3 = 6\n\nPlain text.")


class AskTests(unittest.TestCase):
    def ask(self, content, finish_reason="stop", schema=None):
        reply = {"choices": [{"message": {"content": content}, "finish_reason": finish_reason}]}
        with patch.object(llm, "urlopen", return_value=io.BytesIO(json.dumps(reply).encode())) as self.sent:
            return llm.ask("Hello", "test", schema)

    def test_sends_the_prompt_and_cleans_the_answer(self):
        self.assertEqual(self.ask("**Tidy** answer."), "Tidy answer.")
        self.assertEqual(json.loads(self.sent.call_args.args[0].data)["messages"][-1], {"role": "user", "content": "Hello"})

    def test_a_schema_gives_parsed_json(self):
        self.assertEqual(self.ask('{"page": 4}', schema={"type": "object"}), {"page": 4})
        self.assertEqual(json.loads(self.sent.call_args.args[0].data)["response_format"]["json_schema"]["schema"], {"type": "object"})

    def test_empty_or_cut_off_answers_are_errors(self):
        for reply in ((None,), ("  ",), ("Half an ans", "length")):
            with self.assertRaisesRegex(llm.LLMError, "did not finish"):
                self.ask(*reply)

    def test_server_down_is_reported_plainly(self):
        with patch.object(llm, "URL", "http://127.0.0.1:1/"), self.assertRaisesRegex(llm.LLMError, "port 8000"):
            llm.ask("Hello", "test")


if __name__ == "__main__":
    unittest.main()
