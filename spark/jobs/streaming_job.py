"""Job Spark Structured Streaming : Kafka (tickets.raw) -> enrichissement -> MongoDB.

* Tickets valides  : dédoublonnés, enrichis (catégorie, sentiment, priorité), puis
  écrits dans MongoDB par upsert (rejeu sans doublon).
* Tickets rejetés  : envoyés dans ``tickets.dlq`` avec le message d'origine et la
  raison du rejet, au lieu d'être supprimés silencieusement.

Garanties : MongoDB est idempotent ; la DLQ est en "au moins une fois" (un rejeu de
lot peut y dupliquer un message).
"""
from __future__ import annotations

import logging
import os
from collections.abc import Callable
from dataclasses import dataclass

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F

from jobs.metrics_writer import refresh_metrics_and_alerts
from jobs.mongo_writer import ensure_indexes, save_tickets
from jobs.schemas import TICKET_SCHEMA
from jobs.transformations import (
    SentimentClassifier,
    classify_sentiment,
    extract_invalid_tickets,
    transform_tickets,
)

LOGGER = logging.getLogger("supportstream.streaming")


@dataclass(frozen=True)
class Settings:
    kafka_servers: str
    topic: str
    dlq_topic: str
    checkpoint_dir: str
    trigger_seconds: int
    max_offsets_per_trigger: int
    sentiment_engine: str  # "transformer" (NLP) ou "rules" (baseline)

    @classmethod
    def from_env(cls) -> Settings:
        return cls(
            kafka_servers=os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:19092"),
            topic=os.getenv("KAFKA_TOPIC", "tickets.raw"),
            dlq_topic=os.getenv("KAFKA_TOPIC_DLQ", "tickets.dlq"),
            checkpoint_dir=os.getenv("CHECKPOINT_DIR", "/app/checkpoints/tickets"),
            trigger_seconds=int(os.getenv("TRIGGER_SECONDS", "10")),
            # Borne la taille d'un lot : l'inférence NLP sur CPU est lente.
            max_offsets_per_trigger=int(os.getenv("MAX_OFFSETS_PER_TRIGGER", "500")),
            sentiment_engine=os.getenv("SENTIMENT_ENGINE", "transformer").lower(),
        )


def select_sentiment_classifier(engine: str) -> SentimentClassifier:
    if engine == "rules":
        return classify_sentiment
    if engine == "transformer":
        # Import tardif : torch/transformers ne sont requis que dans ce mode.
        from jobs.nlp import build_sentiment_classifier

        return build_sentiment_classifier()
    raise ValueError(f"SENTIMENT_ENGINE inconnu : {engine!r} (attendu : transformer | rules)")


def parse_stream(raw: DataFrame) -> DataFrame:
    """Décode le JSON Kafka en conservant le message d'origine (utile pour la DLQ)."""
    return (
        raw.select(F.col("value").cast("string").alias("raw_json"))
        .withColumn("ticket", F.from_json(F.col("raw_json"), TICKET_SCHEMA))
        .select("raw_json", "ticket.*")
    )


def build_dlq_payload(invalid: DataFrame) -> DataFrame:
    """Enveloppe JSON des rejets : message d'origine, raison, horodatage."""
    unparseable = (
        F.col("ticket_id").isNull() & F.col("message").isNull() & F.col("created_at").isNull()
    )
    reason = F.when(unparseable, F.lit("unparseable_payload")).otherwise(
        F.lit("validation_failed")
    )
    envelope = F.struct(
        F.col("raw_json").alias("original"),
        reason.alias("reason"),
        F.current_timestamp().alias("rejected_at"),
    )
    return invalid.select(F.to_json(envelope).alias("value"))


def process_batch(
    batch_df: DataFrame,
    batch_id: int,
    *,
    sentiment_classifier: SentimentClassifier,
    write_valid: Callable[[DataFrame], None],
    write_invalid: Callable[[DataFrame], None],
) -> None:
    """Traite un micro-lot. Les écritures sont injectées pour pouvoir tester la logique."""
    batch_df.persist()  # le lot sert deux fois (valides + rejets) : on ne le relit pas
    try:
        LOGGER.info("Lot %s : %d message(s) reçu(s).", batch_id, batch_df.count())

        valid = transform_tickets(
            batch_df.dropDuplicates(["ticket_id"]),
            sentiment_classifier=sentiment_classifier,
        ).drop("raw_json")
        invalid = build_dlq_payload(extract_invalid_tickets(batch_df))

        # MongoDB d'abord (idempotent) : si la DLQ échoue, le rejeu du lot est sans risque.
        write_valid(valid)
        write_invalid(invalid)
    finally:
        batch_df.unpersist()


def _mongo_sink(valid: DataFrame) -> None:
    valid.foreachPartition(save_tickets)


def _dlq_sink(settings: Settings) -> Callable[[DataFrame], None]:
    def write(invalid: DataFrame) -> None:
        (
            invalid.write.format("kafka")
            .option("kafka.bootstrap.servers", settings.kafka_servers)
            .option("topic", settings.dlq_topic)
            .save()
        )

    return write


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    settings = Settings.from_env()
    LOGGER.info("Démarrage : topic=%s moteur_sentiment=%s", settings.topic, settings.sentiment_engine)

    ensure_indexes()
    classifier = select_sentiment_classifier(settings.sentiment_engine)

    spark = (
        SparkSession.builder.appName("SupportStreamStreaming")
        .config("spark.sql.shuffle.partitions", "2")
        .config("spark.sql.session.timeZone", "UTC")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("WARN")

    raw = (
        spark.readStream.format("kafka")
        .option("kafka.bootstrap.servers", settings.kafka_servers)
        .option("subscribe", settings.topic)
        .option("startingOffsets", "earliest")
        .option("failOnDataLoss", "false")
        .option("maxOffsetsPerTrigger", settings.max_offsets_per_trigger)
        .load()
    )

    dlq_sink = _dlq_sink(settings)

    def handle_batch(batch_df: DataFrame, batch_id: int) -> None:
        process_batch(
            batch_df,
            batch_id,
            sentiment_classifier=classifier,
            write_valid=_mongo_sink,
            write_invalid=dlq_sink,
        )
        # Données dérivées et recalculables : une erreur ne doit pas faire échouer le lot.
        try:
            refresh_metrics_and_alerts()
        except Exception:
            LOGGER.exception("Mise à jour des métriques/alertes impossible.")

    query = (
        parse_stream(raw)
        .writeStream.foreachBatch(handle_batch)
        .option("checkpointLocation", settings.checkpoint_dir)
        .trigger(processingTime=f"{settings.trigger_seconds} seconds")
        .start()
    )
    query.awaitTermination()


if __name__ == "__main__":
    main()