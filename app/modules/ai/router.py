from fastapi import APIRouter

from app.core.config import get_settings
from app.databases.redis import limit_rate
from app.modules.ai.dependencies import AI
from app.modules.ai.schemas import Answer, AskQuestion
from app.modules.auth.dependencies import CurrentUser

router = APIRouter(prefix="/ai", tags=["ai"])


@router.post("/questions")
def ask_question(ask: AskQuestion, user: CurrentUser, ai: AI) -> Answer:
    """Answer a question from one chapter, one book, one shelf or the whole library, with its sources."""
    limit_rate("questions", str(user.id), get_settings().questions_per_minute, 60)
    return ai.answer(ask)
