
"""Accès aux données : toute la logique MongoDB est ici."""
from datetime import UTC, datetime
from typing import Any

from app.database import (
    alerts_collection,
    stats_collection,
    tickets_collection,
)


def get_tickets(
    page: int = 1,
    page_size: int = 20,
    sentiment: str | None = None,
    category: str | None = None,
    priority: str | None = None,
) -> dict[str, Any]:
    filters: dict[str, Any] = {}

    if sentiment:
        filters["sentiment"] = sentiment
    if category:
        filters["category"] = category
    if priority:
        filters["priority"] = priority

    collection = tickets_collection()
    skip = (page - 1) * page_size

    items = list(
        collection.find(filters, {"_id": 0})
        .sort([("created_at", -1), ("ticket_id", 1)])
        .skip(skip)
        .limit(page_size)
    )

    return {
        "items": items,
        "total": collection.count_documents(filters),
        "page": page,
        "page_size": page_size,
    }
def resolve_alert(alert_id: str) -> bool:
    result = alerts_collection().update_one(
        {"alert_id": alert_id},
        {"$set": {"status": "resolved", "resolved_at": datetime.now(UTC)}},
    )
    return result.matched_count > 0

def _group(field: str) -> list[dict[str, Any]]:
    return [
        {
            "$group": {
                "_id": f"${field}",
                "count": {"$sum": 1},
            }
        },
        {"$sort": {"count": -1}},
    ]


def _to_counts(rows: list[dict[str, Any]]) -> dict[str, int]:
    return {
        str(row["_id"]) if row["_id"] is not None else "unknown": row["count"]
        for row in rows
    }


def get_stats() -> dict[str, Any]:
    pipeline = [
        {
            "$facet": {
                "total": [{"$count": "n"}],
                "by_category": _group("category"),
                "by_sentiment": _group("sentiment"),
                "by_priority": _group("priority"),
            }
        }
    ]

    result = next(tickets_collection().aggregate(pipeline), {})
    total_rows = result.get("total", [])

    return {
        "total": total_rows[0]["n"] if total_rows else 0,
        "by_category": _to_counts(result.get("by_category", [])),
        "by_sentiment": _to_counts(result.get("by_sentiment", [])),
        "by_priority": _to_counts(result.get("by_priority", [])),
    }


def get_metric_windows(limit: int = 60) -> dict[str, Any]:
    items = list(
        stats_collection()
        .find({}, {"_id": 0})
        .sort("window_start", -1)
        .limit(limit)
    )

    return {"items": items}


def get_alerts(limit: int = 50) -> dict[str, Any]:
    items = list(
        alerts_collection()
        .find({}, {"_id": 0})
        .sort("created_at", -1)
        .limit(limit)
    )

    return {"items": items}
