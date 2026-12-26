from typing import Annotated

from fastapi import Depends

from app.modules.books.dependencies import Books, Contents, Db
from app.modules.reader.services import ReaderService


def get_reader_service(session: Db, books: Books, contents: Contents) -> ReaderService:
    return ReaderService(session, books, contents)


Reader = Annotated[ReaderService, Depends(get_reader_service)]
