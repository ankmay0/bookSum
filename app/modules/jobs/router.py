from uuid import UUID

from fastapi import APIRouter

from app.modules.auth.dependencies import CurrentUser
from app.modules.jobs.dependencies import Jobs
from app.modules.jobs.schemas import JobOut

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.get("/{job_id}")
def get_job(job_id: UUID, user: CurrentUser, jobs: Jobs) -> JobOut:
    """How far one background job is."""
    return jobs.get(user.id, job_id)
