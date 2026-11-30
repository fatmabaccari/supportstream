import logging
import re
import time

import httpx

from app.rag.config import settings
from app.rag.prompts import SYSTEM_PROMPT, build_user_prompt
from app.rag.retriever import Passage

logger = logging.getLogger('supportstream.rag.llm')

NO_ANSWER = 'INSUFFICIENT_CONTEXT'
CITATION = re.compile(r'\[(\d+)\]')
RETRYABLE = {429, 500, 502, 503, 504}
ATTEMPTS_PER_MODEL = 2


class LLMUnavailableError(RuntimeError):
    pass


def _post(model: str, messages: list[dict]) -> dict:
    url = settings.llm_base_url.rstrip('/') + '/chat/completions'
    headers = {'Authorization': f'Bearer {settings.llm_api_key}'}
    body = {
        'model': model,
        'messages': messages,
        'temperature': 0.1,
        'max_tokens': 1500,
    }
    if settings.llm_reasoning_effort:
        body['reasoning_effort'] = settings.llm_reasoning_effort

    response = httpx.post(
        url, headers=headers, json=body, timeout=settings.llm_timeout
    )
    response.raise_for_status()
    return response.json()['choices'][0]['message']


def call_llm(messages: list[dict]) -> tuple[str, str]:
    """Return (content, model_used). Falls back to the secondary model."""
    if not (settings.llm_base_url and settings.llm_model):
        logger.error('LLM not configured: LLM_BASE_URL or LLM_MODEL is empty.')
        raise LLMUnavailableError('LLM not configured.')

    models = [settings.llm_model]
    fallback = settings.llm_fallback_model
    if fallback and fallback != settings.llm_model:
        models.append(fallback)

    last_error: Exception | None = None
    for model in models:
        for attempt in range(1, ATTEMPTS_PER_MODEL + 1):
            try:
                message = _post(model, messages)
                content = (message.get('content') or '').strip()
                if content:
                    return content, model
                logger.warning('LLM %s: empty response, trying next model.', model)
                break
            except httpx.HTTPStatusError as exc:
                code = exc.response.status_code
                logger.error(
                    'LLM model=%s attempt=%d HTTP %s: %s',
                    model, attempt, code, exc.response.text[:300],
                )
                last_error = exc
                if code not in RETRYABLE:
                    break
            except (httpx.TransportError, KeyError, IndexError, ValueError) as exc:
                logger.error(
                    'LLM model=%s attempt=%d error: %r', model, attempt, exc
                )
                last_error = exc
            if attempt < ATTEMPTS_PER_MODEL:
                time.sleep(2 * attempt)

    raise LLMUnavailableError('LLM call failed.') from last_error


def generate_answer(
    question: str, passages: list[Passage]
) -> tuple[str, list[int], str] | None:
    """Return (answer, cited_indexes, model_used), or None if not answerable."""
    content, model = call_llm(
        [
            {'role': 'system', 'content': SYSTEM_PROMPT},
            {'role': 'user', 'content': build_user_prompt(question, passages)},
        ]
    )

    if content.startswith(NO_ANSWER):
        return None

    cited = {int(n) for n in CITATION.findall(content)}
    valid = set(range(1, len(passages) + 1))
    if not cited or not cited.issubset(valid):
        logger.info('Answer rejected: missing or invalid citations.')
        return None

    return content, sorted(cited), model