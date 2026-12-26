from enum import StrEnum


class Role(StrEnum):
    ADMIN = "admin"
    USER = "user"


class JobKind(StrEnum):
    BUILD = "build"
    CARDS = "cards"


class JobStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"


class OutboxKind(StrEnum):
    SUMMARIES = "index_summaries"
    PASSAGES = "index_passages"
    DELETE = "delete_book"


class OutboxStatus(StrEnum):
    WAITING = "waiting"
    DONE = "done"
    FAILED = "failed"
