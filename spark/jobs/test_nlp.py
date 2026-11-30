from pathlib import Path

import pytest
from nlp import build_sentiment_classifier, predict_sentiments
from pyspark.sql import SparkSession
from transformations import TICKET_SCHEMA, transform_tickets


def _fake_classifier(texts):
    """Simule un transformer : renvoie label + score selon le contenu."""
    outputs = []
    for text in texts:
        if "nul" in text or "terrible" in text:
            outputs.append({"label": "negative", "score": 0.97})
        elif "super" in text:
            outputs.append({"label": "positive", "score": 0.91})
        elif "bof" in text:
            outputs.append({"label": "positive", "score": 0.40})
        else:
            outputs.append({"label": "neutral", "score": 0.80})
    return outputs


def test_predict_handles_empty_and_labels():
    texts = ["Service nul", None, "   ", "Support super", "Question simple"]
    assert predict_sentiments(texts, _fake_classifier) == [
        "negative", "neutral", "neutral", "positive", "neutral"]


def test_low_confidence_falls_back_to_neutral():
    assert predict_sentiments(["bof"], _fake_classifier, min_confidence=0.5) == ["neutral"]
    assert predict_sentiments(["bof"], _fake_classifier, min_confidence=0.3) == ["positive"]


def test_batching_covers_every_text():
    texts = [f"super {i}" for i in range(70)]
    assert predict_sentiments(texts, _fake_classifier, batch_size=32) == ["positive"] * 70


def test_unknown_label_fails_loudly():
    with pytest.raises(ValueError):
        predict_sentiments(["x"], lambda batch: [{"label": "mixed", "score": 1.0}] * len(batch))


def test_udf_end_to_end_in_spark():
    session = (
        SparkSession.builder.master("local[1]")
        .appName("tests-nlp")
        .config("spark.sql.shuffle.partitions", "1")
        .getOrCreate()
    )
    session.sparkContext.addPyFile(str(Path(__file__).with_name("nlp.py")))
    try:
        classifier = build_sentiment_classifier(
            "fake-model", pipeline_factory=lambda name: _fake_classifier)
        data = [
            ("a", "C1", "2026-11-27T10:00:00Z", "Le service est nul", "web", "fr", "x", "open"),
            ("b", "C1", "2026-11-27T10:00:00Z", "Support super", "web", "fr", "x", "open"),
        ]
        rows = {
            r["ticket_id"]: r["sentiment"]
            for r in transform_tickets(
                session.createDataFrame(data, TICKET_SCHEMA), sentiment_classifier=classifier
            ).collect()
        }
        assert rows == {"a": "negative", "b": "positive"}
    finally:
        session.stop()