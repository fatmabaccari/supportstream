"""Métriques par fenêtre de 15 min (ticket_stats) et alertes de pic de volume (alerts).

Recalculées depuis la collection tickets après chaque lot : idempotent, sans doublon.
"""
from __future__ import annotations

import logging
import os
from datetime import UTC, datetime, timedelta

from pymongo import ASCENDING, UpdateOne
from pymongo.errors import OperationFailure

from jobs.mongo_writer import _database_name, _open_client

LOGGER = logging.getLogger("supportstream.metrics")
WINDOW_MINUTES = 15


def _floor(moment: datetime) -> datetime:
    return moment.replace(
        minute=moment.minute - moment.minute % WINDOW_MINUTES, second=0, microsecond=0
    )


def _ensure_index(collection, field: str) -> None:
    try:
        collection.create_index([(field, ASCENDING)], unique=True)
    except OperationFailure as error:
        LOGGER.warning("Index %s non créé : %s", field, error)


def refresh_metrics_and_alerts() -> None:
    lookback = int(os.getenv("METRICS_LOOKBACK_MINUTES", "1440"))
    factor = float(os.getenv("ALERT_SPIKE_FACTOR", "3"))
    min_count = int(os.getenv("ALERT_MIN_COUNT", "50"))
    fixed_baseline = os.getenv("ALERT_BASELINE")  # vide = moyenne des fenêtres précédentes
    since = _floor(datetime.now(UTC) - timedelta(minutes=lookback))

    client = _open_client()
    try:
        db = client[_database_name()]
        stats = db[os.getenv("METRICS_COLLECTION", "ticket_stats")]
        alerts = db[os.getenv("ALERTS_COLLECTION", "alerts")]
        _ensure_index(stats, "window_start")
        _ensure_index(alerts, "alert_id")

        rows = list(
            db["tickets"].aggregate(
                [
                    {"$match": {"created_at": {"$gte": since}}},
                    {
                        "$group": {
                            "_id": {
                                "$dateTrunc": {
                                    "date": "$created_at",
                                    "unit": "minute",
                                    "binSize": WINDOW_MINUTES,
                                }
                            },
                            "ticket_count": {"$sum": 1},
                            "negative_count": {
                                "$sum": {"$cond": [{"$eq": ["$sentiment", "negative"]}, 1, 0]}
                            },
                            "urgent_count": {
                                "$sum": {"$cond": [{"$eq": ["$priority", "high"]}, 1, 0]}
                            },
                        }
                    },
                    {"$sort": {"_id": 1}},
                ]
            )
        )
        if not rows:
            return

        now = datetime.now(UTC)
        stats.bulk_write(
            [
                UpdateOne(
                    {"window_start": row["_id"]},
                    {
                        "$set": {
                            "window_start": row["_id"],
                            "window_end": row["_id"] + timedelta(minutes=WINDOW_MINUTES),
                            "ticket_count": row["ticket_count"],
                            "negative_count": row["negative_count"],
                            "urgent_count": row["urgent_count"],
                            "negative_percentage": round(
                                row["negative_count"] * 100 / row["ticket_count"], 1
                            ),
                            "updated_at": now,
                        }
                    },
                    upsert=True,
                )
                for row in rows
            ],
            ordered=False,
        )

        # Alertes : on n'évalue que les deux dernières fenêtres.
        counts = [row["ticket_count"] for row in rows]
        for i in range(max(0, len(rows) - 2), len(rows)):
            if fixed_baseline:
                baseline = float(fixed_baseline)
            else:
                history = counts[max(0, i - 12) : i]
                if not history:
                    continue
                baseline = sum(history) / len(history)
            count = counts[i]
            if baseline <= 0 or count < max(min_count, factor * baseline):
                continue

            start = rows[i]["_id"]
            alerts.update_one(
                {"alert_id": f"volume_spike:{start.strftime('%Y%m%dT%H%M')}"},
                {
                    "$set": {
                        "type": "volume_spike",
                        "severity": "critical" if count >= 5 * baseline else "high",
                        "message": f"{count} tickets sur 15 min (référence : {baseline:.0f})",
                        "window_start": start,
                        "window_end": start + timedelta(minutes=WINDOW_MINUTES),
                        "ticket_count": count,
                        "baseline": round(baseline, 1),
                    },
                    "$setOnInsert": {"created_at": now},
                },
                upsert=True,
            )
    finally:
        client.close()