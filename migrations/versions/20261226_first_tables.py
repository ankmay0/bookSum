"""First tables, and the search configuration for book texts."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, TSVECTOR

revision = "20261226_first_tables"
down_revision = None
branch_labels = None
depends_on = None

WORDS = "to_tsvector('book_text'::regconfig, regexp_replace(text, '[^[:alnum:]]+', ' ', 'g'))"


def text(name: str) -> sa.Column:
    return sa.Column(name, sa.String, nullable=False)


def number(name: str) -> sa.Column:
    return sa.Column(name, sa.Integer, nullable=False)


def book_id() -> sa.Column:
    return sa.Column("book_id", sa.Uuid, sa.ForeignKey("books.id", ondelete="CASCADE"), nullable=False)


def create_table(name: str, *parts: sa.schema.SchemaItem) -> None:
    now = {"server_default": sa.func.now(), "nullable": False}
    op.create_table(
        name,
        sa.Column("id", sa.Uuid, primary_key=True),
        *parts,
        sa.Column("created_at", sa.DateTime(timezone=True), **now),
        sa.Column("updated_at", sa.DateTime(timezone=True), **now),
    )


def upgrade() -> None:
    # English word stems, no accents, no stop words: "Who is it?" must still find something
    op.execute("CREATE EXTENSION IF NOT EXISTS unaccent")
    op.execute("CREATE TEXT SEARCH DICTIONARY english_stems (TEMPLATE = snowball, LANGUAGE = english)")
    op.execute("CREATE TEXT SEARCH CONFIGURATION book_text (COPY = simple)")
    op.execute(
        "ALTER TEXT SEARCH CONFIGURATION book_text ALTER MAPPING FOR asciiword, word, numword WITH unaccent, english_stems"
    )

    create_table(
        "books",
        sa.Column("owner_id", sa.Uuid, nullable=False),
        text("file_hash"),
        text("filename"),
        sa.Column("storage_key", sa.String),
        text("title"),
        text("shelf"),
        text("unit"),
        number("pages"),
        sa.Column("seconds", sa.Float, nullable=False),
        sa.Column("ready", sa.Boolean, nullable=False),
        sa.UniqueConstraint("owner_id", "file_hash"),
    )
    create_table(
        "summaries",
        book_id(),
        number("position"),
        text("level"),
        text("chapter"),
        number("page"),
        number("last_page"),
        text("text"),
        sa.UniqueConstraint("book_id", "position"),
    )
    create_table(
        "passages",
        book_id(),
        number("position"),
        number("page"),
        number("offset"),
        text("chapter"),
        text("section"),
        text("text"),
        sa.Column("words", TSVECTOR, sa.Computed(WORDS, persisted=True), nullable=False),
        sa.UniqueConstraint("book_id", "position"),
    )
    create_table(
        "figures", book_id(), number("page"), number("offset"), text("caption"), text("mime"), text("storage_key")
    )
    create_table(
        "cards",
        sa.Column("owner_id", sa.Uuid, nullable=False),
        book_id(),
        number("number"),
        text("chapter"),
        number("first_position"),
        number("last_position"),
        number("page"),
        number("last_page"),
        sa.Column("card", JSONB, nullable=False),
        sa.Column("condensed", JSONB, nullable=False),
        number("card_words"),
        number("condensed_words"),
        number("source_words"),
        sa.Column("done", sa.Boolean, nullable=False),
        sa.Column("ticked", ARRAY(sa.Integer), nullable=False),
        sa.UniqueConstraint("book_id", "number"),
    )
    create_table(
        "overviews",
        book_id(),
        text("author"),
        text("paragraph"),
        sa.Column("ideas", ARRAY(sa.String), nullable=False),
        sa.UniqueConstraint("book_id"),
    )
    create_table(
        "jobs",
        sa.Column("owner_id", sa.Uuid, nullable=False),
        book_id(),
        text("kind"),
        text("status"),
        text("step"),
        sa.Column("error", sa.String),
    )
    create_table(
        "outbox_events",
        text("kind"),
        sa.Column("book_id", sa.Uuid, nullable=False),
        text("status"),
        number("attempts"),
        sa.Column("next_try_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("error", sa.String),
    )

    op.create_index(None, "books", ["owner_id"])
    op.create_index("ix_passages_words", "passages", ["words"], postgresql_using="gin")
    op.create_index(None, "passages", ["book_id", "page"])
    op.create_index(None, "figures", ["book_id"])
    op.create_index(None, "cards", ["owner_id"])
    op.create_index(None, "jobs", ["book_id"])
    op.create_index(None, "jobs", ["status", "updated_at"])
    active = sa.text("status IN ('queued', 'running')")
    op.create_index("uq_jobs_active", "jobs", ["book_id"], unique=True, postgresql_where=active)
    op.create_index(None, "outbox_events", ["status", "next_try_at"])


def downgrade() -> None:
    for name in ("outbox_events", "jobs", "overviews", "cards", "figures", "passages", "summaries", "books"):
        op.drop_table(name)
    op.execute("DROP TEXT SEARCH CONFIGURATION book_text")
    op.execute("DROP TEXT SEARCH DICTIONARY english_stems")
