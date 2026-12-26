# 1. No graph database

Accepted, 27 December 2026

**Why it came up:** The guidelines list Neo4j for when graph traversal is needed. Books, chapters, passages and cards form a simple tree.

**Decision:** PostgreSQL holds it all. Add Neo4j when a feature follows links between many books, such as shared ideas or people.

**What follows:** One database less to run, back up and keep in step.
