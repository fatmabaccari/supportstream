"""Classifieur de sentiment NLP multilingue (français, anglais, arabe) pour Spark.

Utilise un transformer pré-entraîné (par défaut XLM-RoBERTa fine-tuné sur le
sentiment, 3 classes) exposé comme ``SentimentClassifier`` (voir transformations.py)
via un ``pandas_udf`` : l'inférence se fait par lots, et le modèle est chargé une
seule fois par processus Python (et non à chaque ligne ni à chaque micro-lot).

Utilisation :

    from nlp import build_sentiment_classifier
    from transformations import transform_tickets

    enriched = transform_tickets(raw, sentiment_classifier=build_sentiment_classifier())

Configuration par variables d'environnement :
    SENTIMENT_MODEL           identifiant Hugging Face du modèle
    SENTIMENT_MIN_CONFIDENCE  en dessous de ce score, le résultat devient "neutral"
"""
from __future__ import annotations

import os
from collections.abc import Callable, Sequence
from typing import Any, Final

import pandas as pd
from pyspark.sql import Column
from pyspark.sql.functions import pandas_udf
from pyspark.sql.types import StringType

DEFAULT_MODEL: Final[str] = "cardiffnlp/twitter-xlm-roberta-base-sentiment"
MAX_TOKENS: Final[int] = 256
NEUTRAL: Final[str] = "neutral"

# Libellés possibles selon la configuration du modèle -> libellés du pipeline.
_LABELS: Final[dict[str, str]] = {
    "negative": "negative",
    "neutral": "neutral",
    "positive": "positive",
    "label_0": "negative",
    "label_1": "neutral",
    "label_2": "positive",
}

PipelineFactory = Callable[[str], Callable[[list[str]], list[dict[str, Any]]]]


def _default_pipeline_factory(model_name: str):
    """Charge le modèle Hugging Face (import tardif : torch n'est requis qu'ici)."""
    from transformers import pipeline

    return pipeline(
        "sentiment-analysis",
        model=model_name,
        truncation=True,
        max_length=MAX_TOKENS,
        device=-1,  # CPU
    )


# Cache par processus Python (un exécuteur Spark = un chargement du modèle).
_CLASSIFIERS: dict[str, Any] = {}


def _get_classifier(model_name: str, factory: PipelineFactory):
    if model_name not in _CLASSIFIERS:
        _CLASSIFIERS[model_name] = factory(model_name)
    return _CLASSIFIERS[model_name]


def _to_label(raw_label: str) -> str:
    try:
        return _LABELS[raw_label.strip().lower()]
    except KeyError as error:
        raise ValueError(
            f"Libellé de sentiment inconnu : {raw_label!r} (attendus : {sorted(_LABELS)})"
        ) from error


def predict_sentiments(
    texts: Sequence[str | None],
    classifier: Callable[[list[str]], list[dict[str, Any]]],
    *,
    batch_size: int = 32,
    min_confidence: float = 0.0,
) -> list[str]:
    """Classe une liste de textes. Fonction pure, testable sans modèle ni Spark.

    Les textes vides ou nuls reçoivent "neutral" sans appel au modèle.
    """
    results = [NEUTRAL] * len(texts)
    to_score = [
        (index, text.strip())
        for index, text in enumerate(texts)
        if isinstance(text, str) and text.strip()
    ]
    for start in range(0, len(to_score), batch_size):
        chunk = to_score[start : start + batch_size]
        outputs = classifier([text for _, text in chunk])
        for (index, _), output in zip(chunk, outputs):
            label = _to_label(output["label"])
            results[index] = label if output["score"] >= min_confidence else NEUTRAL
    return results


def build_sentiment_classifier(
    model_name: str | None = None,
    *,
    batch_size: int = 32,
    min_confidence: float | None = None,
    pipeline_factory: PipelineFactory | None = None,
) -> Callable[[Column], Column]:
    """Retourne un ``SentimentClassifier`` basé sur un transformer."""
    name = model_name or os.getenv("SENTIMENT_MODEL", DEFAULT_MODEL)
    threshold = (
        min_confidence
        if min_confidence is not None
        else float(os.getenv("SENTIMENT_MIN_CONFIDENCE", "0.0"))
    )
    factory = pipeline_factory or _default_pipeline_factory

    @pandas_udf(StringType())
    def _sentiment(texts: pd.Series) -> pd.Series:
        classifier = _get_classifier(name, factory)
        labels = predict_sentiments(
            texts.tolist(), classifier, batch_size=batch_size, min_confidence=threshold
        )
        return pd.Series(labels, index=texts.index)

    return lambda text: _sentiment(text)