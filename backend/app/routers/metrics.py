from fastapi import APIRouter, Query

from app.models import MetricsResponse, Stats
from app.services.ticket_service import get_metric_windows, get_stats

router = APIRouter(prefix="/api/v1", tags=["Metrics"])


@router.get("/stats/", response_model=Stats)
def stats():
    """Compteurs globaux, utilisés par le tableau de bord."""
    return get_stats()


@router.get("/metrics/", response_model=MetricsResponse)
def metrics(limit: int = Query(60, ge=1, le=500)):
    """Fenêtres de 15 minutes calculées par Spark (ticket_stats)."""
    return get_metric_windows(limit=limit)