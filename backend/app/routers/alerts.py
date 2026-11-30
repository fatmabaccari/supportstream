from fastapi import APIRouter, HTTPException, Query

from app.models import AlertsResponse
from app.services.ticket_service import get_alerts, resolve_alert

router = APIRouter(prefix="/api/v1/alerts", tags=["Alerts"])


@router.get("/", response_model=AlertsResponse)
def list_alerts(limit: int = Query(50, ge=1, le=200)):
    return get_alerts(limit=limit)


@router.post("/{alert_id}/resolve")
def resolve(alert_id: str):
    if not resolve_alert(alert_id):
        raise HTTPException(status_code=404, detail="Alert not found.")
    return {"alert_id": alert_id, "status": "resolved"}