from fastapi import APIRouter, Query

from app.models import Priority, Sentiment, TicketPage
from app.services.ticket_service import get_tickets

router = APIRouter(prefix="/api/v1/tickets", tags=["Tickets"])


@router.get("/", response_model=TicketPage)
def list_tickets(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    sentiment: Sentiment | None = None,
    category: str | None = None,
    priority: Priority | None = None,
):
    return get_tickets(
        page=page,
        page_size=page_size,
        sentiment=sentiment,
        category=category,
        priority=priority,
    )