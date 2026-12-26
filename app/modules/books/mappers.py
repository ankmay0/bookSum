from app.modules.books.models import Passage, Summary
from app.modules.books.schemas import Hit


def to_hit(row: Summary | Passage) -> Hit:
    if isinstance(row, Summary):
        return Hit(
            kind="summary",
            book_id=row.book_id,
            chapter=row.chapter,
            page=row.page,
            last_page=row.last_page,
            text=row.text,
        )
    return Hit(
        kind="original", book_id=row.book_id, chapter=row.chapter, page=row.page, last_page=row.page, text=row.text
    )
