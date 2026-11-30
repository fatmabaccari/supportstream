import pytest
from pyspark.sql import SparkSession
from transformations import TICKET_SCHEMA, extract_invalid_tickets, transform_tickets


@pytest.fixture(scope="module")
def spark():
    session = (
        SparkSession.builder.master("local[1]")
        .appName("tests-transformations")
        .config("spark.sql.shuffle.partitions", "1")
        .getOrCreate()
    )
    yield session
    session.stop()


def _row(ticket_id, message, created_at="2026-11-27T21:16:26.545838Z"):
    return (ticket_id, "CUS-1", created_at, message, "web", "en", "account", "open")


def _by_id(dataframe):
    return {row["ticket_id"]: row for row in dataframe.collect()}


def test_enrichment(spark):
    data = [
        _row("t1", "I was charged twice for my last transaction"),
        _row("t2", "The service is down, this is urgent"),
        _row("t3", "Thanks, great support"),
        _row("t4", "Please download the latest invoice"),
    ]
    rows = _by_id(transform_tickets(spark.createDataFrame(data, TICKET_SCHEMA)))

    assert (rows["t1"]["category"], rows["t1"]["sentiment"], rows["t1"]["priority"]) == (
        "payment", "negative", "normal")
    assert (rows["t2"]["sentiment"], rows["t2"]["priority"]) == ("negative", "high")
    assert rows["t3"]["sentiment"] == "positive"
    # "download" ne doit pas déclencher la règle "down"
    assert (rows["t4"]["sentiment"], rows["t4"]["priority"]) == ("neutral", "normal")


def test_invalid_tickets_are_split(spark):
    data = [
        _row("ok", "How can I update my profile?"),
        _row(None, "missing id"),
        _row("empty", "   "),
        _row("bad-date", "hello", created_at="not-a-date"),
    ]
    dataframe = spark.createDataFrame(data, TICKET_SCHEMA)

    assert [r["ticket_id"] for r in transform_tickets(dataframe).collect()] == ["ok"]
    assert extract_invalid_tickets(dataframe).count() == 3


def test_sentiment_classifier_is_replaceable(spark):
    from pyspark.sql import functions as F

    dataframe = spark.createDataFrame([_row("t1", "anything")], TICKET_SCHEMA)
    result = transform_tickets(dataframe, sentiment_classifier=lambda text: F.lit("positive"))

    assert result.collect()[0]["sentiment"] == "positive"


def test_french_rules_with_accents(spark):
    data = [
        _row("f1", "J'ai été débité deux fois pour le même paiement"),
        _row("f2", "Impossible de me connecter, mot de passe refusé"),
        _row("f3", "Mon abonnement est en panne, c'est URGENT"),
        _row("f4", "Merci, le support est parfait"),
        _row("f5", "Pouvez-vous m'expliquer le fonctionnement ?"),
    ]
    rows = _by_id(transform_tickets(spark.createDataFrame(data, TICKET_SCHEMA)))

    assert (rows["f1"]["category"], rows["f1"]["sentiment"]) == ("payment", "negative")
    assert (rows["f2"]["category"], rows["f2"]["sentiment"]) == ("account", "negative")
    assert (rows["f3"]["category"], rows["f3"]["priority"]) == ("subscription", "high")
    assert rows["f4"]["sentiment"] == "positive"
    assert (rows["f5"]["category"], rows["f5"]["sentiment"], rows["f5"]["priority"]) == (
        "other", "neutral", "normal")