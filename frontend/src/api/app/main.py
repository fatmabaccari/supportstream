import os

from fastapi import APIRouter, FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from pymongo import DESCENDING, MongoClient

app = FastAPI(title="SupportStream API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:3000",
        "http://localhost:3000",
        "http://localhost:5173",
    ],
    allow_methods=["GET"],
    allow_headers=["*"],
)

client = MongoClient(os.environ["MONGO_URI"], serverSelectionTimeoutMS=10_000)
tickets = client[os.getenv("MONGO_DATABASE", "supportstream")]["tickets"]

router = APIRouter(prefix="/api/v1")


@app.get("/health")
def health():
    return {"status": "ok"}


@router.get("/tickets/")
def list_tickets(limit: int = Query(50, ge=1, le=500)):
    cursor = tickets.find({}, {"_id": 0}).sort("created_at", DESCENDING).limit(limit)
    return {"items": list(cursor), "total": tickets.estimated_document_count()}


@router.get("/stats/")
def stats():
    def count_by(field: str) -> dict:
        rows = tickets.aggregate(
            [
                {"$group": {"_id": f"${field}", "count": {"$sum": 1}}},
                {"$sort": {"count": -1}},
            ]
        )
        return {row["_id"]: row["count"] for row in rows}

    return {
        "total": tickets.estimated_document_count(),
        "by_category": count_by("category"),
        "by_sentiment": count_by("sentiment"),
        "by_priority": count_by("priority"),
    }


app.include_router(router)