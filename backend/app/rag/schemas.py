from typing import Literal

from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1000)


class SourceRef(BaseModel):
    index: int
    source: str
    title: str
    score: float


class AnswerResponse(BaseModel):
    request_id: str
    status: Literal['draft', 'insufficient_context']
    answer: str | None = None
    message: str | None = None
    sources: list[SourceRef] = []
    requires_human_validation: bool = True
    model: str | None = None