"""Prompts for the reader cards. Raise VERSION with every change."""

VERSION = "1"

CONDENSE_PROMPT = """TEXT ({total} words):
{text}

END OF TEXT

Write the condensed version of this text for a busy reader, in about {words} words: {count} sentences and no more. Three quarters of the text goes.
Retell the main points in the same order, in your own short sentences, in paragraphs of three to five sentences with an empty line between them. Never copy whole paragraphs. \
Keep the best example, and at most one telling line quoted word for word in “ ”.
Use only the text above, add nothing. Write as the book does, never "the author says" or "the text". Write in the language of the text.
Put a short heading on the first line, then the condensed text.{again}"""

CARD_PROMPT = """CHAPTER: {title}
{text}

END OF CHAPTER

Write a reader card for this chapter, for a busy reader who has not read the book. Use only the chapter above. Plain, concrete words in the chapter's language.

one_line: the chapter in one sentence of at most 25 words.
ideas: the three to five key ideas, each one or two full sentences.
diagram: the one framework, list or sequence that explains the chapter best. kind "steps" when the order matters, otherwise "grid". \
Two to seven items, each with a label of one to five words and a detail of at most 12 words.
quotes: three memorable sentences copied word for word from the chapter, best first, 6 to 35 words each.
actions: two small things the reader can do this week, based on the chapter.
question: one quick question that checks whether the reader got the main point. answer: its short answer."""

OVERVIEW_PROMPT = """These are the opening pages and the key ideas of every chapter of one book.

author: the author's name exactly as printed in the OPENING PAGES, or an empty string if it is not there.
paragraph: the whole book in one paragraph of 60 to 90 words, from the CHAPTERS only.
ideas: the five biggest ideas of the book, from the CHAPTERS only, one short sentence each.
Write in the language of the book.

OPENING PAGES:
{opening}

CHAPTERS:
{chapters}"""
