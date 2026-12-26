# 2. The search index follows PostgreSQL

Accepted, 27 December 2026

**Why it came up:** A book is stored in PostgreSQL and Qdrant, which cannot be saved in one step.

**Decision:** The change and a note about it are saved together in PostgreSQL (`outbox_events`). A worker carries the notes out and tries again after a failure.

**What follows:** The index can lag behind by up to a minute. It can always be built again, so it is not in the backup.
