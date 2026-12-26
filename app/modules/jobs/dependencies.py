from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from app.databases.postgres import get_session
from app.modules.jobs.services import JobService


def get_job_service(session: Annotated[Session, Depends(get_session)]) -> JobService:
    return JobService(session)


Jobs = Annotated[JobService, Depends(get_job_service)]
