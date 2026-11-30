"""Connexion MongoDB de l'API (compte applicatif, jamais le compte root)."""
import logging
import os

from pymongo import MongoClient
from pymongo.collection import Collection
from pymongo.database import Database

LOGGER = logging.getLogger("supportstream.api.database")

TICKETS_COLLECTION = "tickets"
STATS_COLLECTION = "ticket_stats"
ALERTS_COLLECTION = "alerts"


def _require_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Variable d'environnement obligatoire manquante : {name}")
    return value


MONGO_URI = _require_env("MONGO_URI")
MONGO_DATABASE = os.getenv("MONGO_DATABASE", "supportstream")

# tz_aware : les dates reviennent en UTC avec fuseau, donc sérialisées avec "+00:00".
client = MongoClient(
    MONGO_URI,
    serverSelectionTimeoutMS=5000,
    appname="supportstream-api",
    tz_aware=True,
)

database: Database = client[MONGO_DATABASE]


def tickets_collection() -> Collection:
    return database[TICKETS_COLLECTION]


def stats_collection() -> Collection:
    return database[STATS_COLLECTION]


def alerts_collection() -> Collection:
    return database[ALERTS_COLLECTION]


def check_database() -> bool:
    """Lève une exception PyMongo si la base est injoignable."""
    client.admin.command("ping")
    return True


def close_client() -> None:
    client.close()
    LOGGER.info("Connexion MongoDB fermée.")