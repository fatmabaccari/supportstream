"""Écriture idempotente des tickets dans MongoDB (upsert sur ``ticket_id``).

Rejouer un lot (reprise après panne, retry Spark) ne crée donc aucun doublon.
L'URI de connexion contient un mot de passe : elle ne doit jamais être journalisée.
"""
from __future__ import annotations

import logging
import os
from collections.abc import Iterable, Iterator
from itertools import islice

from pymongo import ASCENDING, DESCENDING, MongoClient, UpdateOne
from pymongo.collection import Collection
from pymongo.errors import OperationFailure

LOGGER = logging.getLogger("supportstream.mongo")

COLLECTION_NAME = "tickets"
CHUNK_SIZE = 1000
# Codes MongoDB : index déjà présent sous un autre nom / avec d'autres options.
_INDEX_CONFLICT_CODES = {85, 86}


def _database_name() -> str:
    return os.getenv("MONGO_DATABASE", "supportstream")


def _open_client() -> MongoClient:
    return MongoClient(
        os.environ["MONGO_URI"],
        serverSelectionTimeoutMS=10_000,
        appname="supportstream-spark",
    )


def _tickets(client: MongoClient) -> Collection:
    return client[_database_name()][COLLECTION_NAME]


def ensure_indexes() -> None:
    """Crée les index nécessaires (idempotent). À appeler une fois, depuis le driver."""
    client = _open_client()
    try:
        collection = _tickets(client)
        for keys, options in (
            ([("ticket_id", ASCENDING)], {"unique": True}),
            ([("created_at", DESCENDING)], {}),
        ):
            try:
                collection.create_index(keys, **options)
            except OperationFailure as error:
                if error.code not in _INDEX_CONFLICT_CODES:
                    raise
                LOGGER.warning("Index %s déjà défini autrement, conservé tel quel.", keys)
    finally:
        client.close()


def build_operations(rows: Iterable) -> Iterator[UpdateOne]:
    """Transforme des Row Spark en upserts MongoDB."""
    for row in rows:
        document = row.asDict(recursive=True)
        yield UpdateOne({"ticket_id": document["ticket_id"]}, {"$set": document}, upsert=True)


def save_tickets(rows: Iterable) -> None:
    """Écrit une partition Spark dans MongoDB, par blocs pour borner la mémoire.

    Toute erreur est propagée : le lot échoue, Spark le rejoue depuis le checkpoint,
    et l'upsert garantit que le rejeu est sans effet de bord.
    """
    operations = build_operations(rows)
    client = _open_client()
    try:
        collection = _tickets(client)
        written = 0
        while chunk := list(islice(operations, CHUNK_SIZE)):
            collection.bulk_write(chunk, ordered=False)
            written += len(chunk)
        if written:
            LOGGER.info("%d ticket(s) écrit(s) dans MongoDB.", written)
    finally:
        client.close()