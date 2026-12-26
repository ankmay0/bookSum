"""The prompt that checks statements against their source. Raise VERSION with every change."""

VERSION = "1"

CHECK_PROMPT = """SOURCE:
{source}

END OF SOURCE

STATEMENTS:
{claims}

Check each statement against the source. Answer "no" only when the statement has an invented or wrong fact, name, number, cause or opinion. \
Answer "yes" when the source backs it up: a shorter wording, a translation or a fair summary of the source counts, \
and so does a statement that says the source does not mention something."""
