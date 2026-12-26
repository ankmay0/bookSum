# 5. No LangGraph checkpointer yet

Accepted, 27 December 2026

**Why it came up:** A checkpointer lets a flow go on in the middle. Finished cards are already saved one by one, and a question takes seconds.

**Decision:** Do not use one. An interrupted job starts again and skips the finished cards.

**What follows:** A restart while a book is summarised repeats those model calls. Add one when a flow has to wait for a person.
