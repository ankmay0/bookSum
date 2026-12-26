from typing import Annotated

from fastapi import Query
from pydantic import BaseModel, ConfigDict


class Schema(BaseModel):
    """Can be read straight from a database row."""

    model_config = ConfigDict(from_attributes=True)


class Page[T](BaseModel):
    items: list[T]
    total: int
    limit: int
    offset: int


class ErrorReply(BaseModel):
    code: str
    message: str
    request_id: str


Limit = Annotated[int, Query(ge=1, le=200, description="How many to return")]
Offset = Annotated[int, Query(ge=0, description="How many to skip")]
