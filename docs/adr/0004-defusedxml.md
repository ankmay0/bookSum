# 4. defusedxml for EPUB files

Accepted, 27 December 2026

**Why it came up:** EPUB files contain XML from strangers, and the standard parser can be made to use all the memory.

**Decision:** Read it with `defusedxml`, a small package that refuses such files.

**What follows:** One more dependency. It is not in the guidelines, hence this note.
