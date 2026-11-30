import logging
import time
import uuid

from app.rag.generator import generate_answer
from app.rag.retriever import retrieve_context
from app.rag.schemas import AnswerResponse, SourceRef

logger = logging.getLogger('supportstream.rag')

NO_ANSWER_MESSAGE = (
    'No reliable answer was found in the knowledge base. '
    'Please escalate this request to a human agent.'
)


def answer_question(question: str) -> AnswerResponse:
    request_id = str(uuid.uuid4())
    started = time.perf_counter()

    passages = retrieve_context(question)
    result = generate_answer(question, passages) if passages else None

    if result is None:
        response = AnswerResponse(
            request_id=request_id,
            status='insufficient_context',
            message=NO_ANSWER_MESSAGE,
        )
    else:
        text, cited, model = result
        response = AnswerResponse(
            request_id=request_id,
            status='draft',
            answer=text,
            model=model,
            sources=[
                SourceRef(
                    index=i,
                    source=passages[i - 1].source,
                    title=passages[i - 1].title,
                    score=round(passages[i - 1].score, 4),
                )
                for i in cited
            ],
        )

    logger.info(
        'rag request_id=%s status=%s passages=%d top_score=%s '
        'question_len=%d latency_ms=%d',
        request_id,
        response.status,
        len(passages),
        round(passages[0].score, 3) if passages else None,
        len(question),
        int((time.perf_counter() - started) * 1000),
    )
    return response