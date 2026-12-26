"""Prompts for the summaries of a book. Raise VERSION with every change: Langfuse shows it at each call."""

VERSION = "1"

SINGLE_PROMPT = (
    "Summarise this book in about 400 to 600 words. Cover what kind of book it is, its central themes or "
    "argument, the key people or ideas, how it develops, and what a reader takes away. If the text is short, "
    "write less instead of padding. Write in the language of the book.\n\nBOOK TEXT:\n"
)
CHUNK_PROMPT = (
    "The text below is from {title}, in a book. In about 200 to 300 words, summarise it: the main "
    "events, ideas and people, plus anything needed to follow the rest of the book. Only use the text below and write in its language. "
    "Do not call it a part or an excerpt.\n\nTEXT:\n"
)
COMBINE_PROMPT = (
    "Below are summaries of consecutive parts of one {whole}, in order. Using only them, write one overall "
    "summary of the whole {whole} in about {words} words: what it is, its central themes or argument, key "
    "people or ideas, how it develops, and the main takeaways. Write in the same language as the summaries and do not mention the parts or the summaries.\n\n"
)
