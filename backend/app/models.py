"""Schémas Pydantic : contrat de l'API (validation et documentation OpenAPI)."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

# Valeurs acceptées en filtre. Les réponses restent en `str` pour qu'une nouvelle
# valeur produite par Spark ne fasse jamais échouer la sérialisation.
Sentiment = Literal["negative", "neutral", "positive"]
Priority = Literal["normal", "high"]


class Ticket(BaseModel):
    model_config = ConfigDict(extra="ignore")

    ticket_id: str
    customer_id: str | None = None
    message: str
    channel: str | None = None
    language: str | None = None
    product: str | None = None
    status: str | None = None
    category: str | None = None
    sentiment: str | None = None
    priority: str | None = None
    created_at: datetime | None = None
    processed_at: datetime | None = None


class TicketPage(BaseModel):
    items: list[Ticket]
    total: int
    page: int
    page_size: int


class Stats(BaseModel):
    total: int
    by_category: dict[str, int]
    by_sentiment: dict[str, int]
    by_priority: dict[str, int]


class MetricWindow(BaseModel):
    model_config = ConfigDict(extra="ignore")

    window_start: datetime
    window_end: datetime
    ticket_count: int
    negative_count: int
    urgent_count: int
    negative_percentage: float


class MetricsResponse(BaseModel):
    items: list[MetricWindow]


class Alert(BaseModel):
    # Schéma des alertes pas encore figé : les champs inconnus sont conservés.
    model_config = ConfigDict(extra="allow")

    type: str | None = None
    severity: str | None = None
    message: str | None = None
    created_at: datetime | None = None


class AlertsResponse(BaseModel):
    items: list[Alert]