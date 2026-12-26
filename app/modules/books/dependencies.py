from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from app.databases.postgres import get_session
from app.modules.books.outbox import OutboxService
from app.modules.books.services import BookService, ContentService
from app.modules.books.vectors import get_vector_index
from app.providers.storage import get_storage
from app.workers.celery_app import enqueue_job

Db = Annotated[Session, Depends(get_session)]


def get_book_service(session: Db) -> BookService:
    return BookService(session, get_storage, enqueue_job)


def get_content_service(session: Db) -> ContentService:
    return ContentService(session, get_storage, get_vector_index)


def get_outbox_service(session: Db) -> OutboxService:
    return OutboxService(session, get_storage, get_vector_index)


Books = Annotated[BookService, Depends(get_book_service)]
Contents = Annotated[ContentService, Depends(get_content_service)]
Outbox = Annotated[OutboxService, Depends(get_outbox_service)]
