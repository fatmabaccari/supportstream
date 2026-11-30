import json

import pytest
from pyspark.sql import SparkSession
from pyspark.sql.types import StringType, StructField, StructType

from jobs.schemas import TICKET_SCHEMA
from jobs.streaming_job import process_batch, select_sentiment_classifier
from jobs.transformations import classify_sentiment

BATCH_SCHEMA = StructType([StructField("raw_json", StringType(), True), *TICKET_SCHEMA.fields])


@pytest.fixture(scope="module")
def spark():
    session = (
        SparkSession.builder.master("local[1]")
        .appName("tests-streaming-job")
        .config("spark.sql.shuffle.partitions", "1")
        .getOrCreate()
    )
    yield session
    session.stop()


def _ticket(ticket_id, message, created_at="2026-11-27T10:00:00Z"):
    return (f"raw-{ticket_id}", ticket_id, "C1", created_at, message, "web", "fr", "x", "open")


def test_batch_is_split_deduplicated_and_routed(spark):
    batch = spark.createDataFrame(
        [
            _ticket("a", "J'ai été débité deux fois"),
            _ticket("a", "J'ai été débité deux fois"),          # doublon dans le lot
            _ticket(None, "pas d'identifiant"),                  # rejet : validation
            ("{not json", None, None, None, None, None, None, None, None),  # rejet : illisible
        ],
        BATCH_SCHEMA,
    )
    valid_rows, dlq_rows = [], []

    process_batch(
        batch, 1,
        sentiment_classifier=classify_sentiment,
        write_valid=lambda df: valid_rows.extend(df.collect()),
        write_invalid=lambda df: dlq_rows.extend(df.collect()),
    )

    assert [r["ticket_id"] for r in valid_rows] == ["a"]
    assert "raw_json" not in valid_rows[0].asDict()
    assert (valid_rows[0]["category"], valid_rows[0]["sentiment"]) == ("payment", "negative")

    envelopes = sorted((json.loads(r["value"]) for r in dlq_rows), key=lambda e: e["reason"])
    assert [e["reason"] for e in envelopes] == ["unparseable_payload", "validation_failed"]
    assert envelopes[0]["original"] == "{not json"
    assert all("rejected_at" in e for e in envelopes)


def test_unknown_engine_is_rejected():
    with pytest.raises(ValueError):
        select_sentiment_classifier("magic")
    assert select_sentiment_classifier("rules") is classify_sentiment