from fastapi import APIRouter, HTTPException

from app.rag.generator import LLMUnavailableError
from app.rag.schemas import AnswerResponse, AskRequest
from app.rag.service import answer_question

router = APIRouter(prefix='/api/v1/rag', tags=['RAG'])


@router.post('/ask', response_model=AnswerResponse)
def ask(payload: AskRequest):
    try:
        return answer_question(payload.question)
    except LLMUnavailableError:
        raise HTTPException(
            status_code=503,
            detail='The answer generation service is temporarily unavailable.',
        )