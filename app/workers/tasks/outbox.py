from app.databases.postgres import session_scope
from app.modules.books.dependencies import get_outbox_service
from app.workers.celery_app import celery_app


@celery_app.task(name="process_outbox")
def process_outbox() -> None:
    with session_scope() as session:
        get_outbox_service(session).process()
