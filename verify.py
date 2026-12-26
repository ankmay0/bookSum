"""Nothing invented: quotes must be in the book word for word, and statements must be backed by its text."""
from __future__ import annotations

import re

from llm import ask

CHECK_PROMPT = """SOURCE:
{source}

END OF SOURCE

STATEMENTS:
{claims}

Check each statement against the source. Answer "no" only when the statement has an invented or wrong fact, name, number, cause or opinion. \
Answer "yes" when the source backs it up: a shorter wording, a translation or a fair summary of the source counts, \
and so does a statement that says the source does not mention something."""


def unsupported(source: str, claims: list[str]) -> set[int]:
    """The positions of the claims that the source does not back up."""
    if not claims:
        return set()
    numbers = [str(i) for i in range(1, len(claims) + 1)]
    schema = {"type": "object", "properties": {number: {"enum": ["yes", "no"]} for number in numbers},
              "required": numbers, "additionalProperties": False}  # one word per claim, so the reply cannot run away
    numbered = "\n".join(f"{number}. {claim}" for number, claim in zip(numbers, claims))
    found = ask(CHECK_PROMPT.format(source=source, claims=numbered), "check-claims", schema)
    return {i for i, number in enumerate(numbers) if found[number] == "no"}


def sentences(text: str) -> list[str]:
    """Cut text into sentences. Joined together again they give exactly the same text."""
    return re.findall(r".+?(?:[.!?][\"”’)\]]*\s+|\n+|$)", text, re.S)


def find_quote(quote: str, passages: list[str]) -> tuple[int, str] | None:
    """Where the same words stand in the book, and how the book writes them. Punctuation and line breaks may differ."""
    words = re.findall(r"[^\W_]+", quote)
    if not words:
        return None
    pattern = re.compile(r"\b" + r"[\W_]+".join(words) + r"\b[.!?]?", re.I)
    for number, passage in enumerate(passages):
        if match := pattern.search(passage):
            return number, " ".join(match[0].split())
    return None


def fix_quotes(text: str, passages: list[str]) -> str:
    """Give every quote the book's exact words. Words that are not in the book lose their quote marks."""
    def fix(match):
        found = find_quote(match[1], passages)
        if not found:
            return match[1]
        end = match[1][-1] if match[1][-1] in ",.!?;" else ""
        return f"“{found[1].rstrip('.!?')}{end}”"
    return re.sub(r"[“\"]([^“”\"]+)[”\"]", fix, text)
