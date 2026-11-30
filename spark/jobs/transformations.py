"""Transformation et enrichissement des tickets de support (PySpark).

Deux niveaux de classification coexistent :

* Baseline à règles (mots-clés FR/EN), déterministe et testable : mêmes entrées,
  mêmes sorties, aucune dépendance externe. Elle sert pour la catégorie, la
  priorité et, par défaut, le sentiment.
* Modèle NLP (transformer multilingue) pour le sentiment, branché via le paramètre
  ``sentiment_classifier`` de ``transform_tickets`` (voir ``nlp.py``).

Limites de la baseline : pas de gestion de la négation ("pas bon" est classé
neutre, "not good" positif), de l'ironie ni de l'arabe. C'est précisément ce que
le modèle NLP doit corriger.

Les fonctions sont pures (DataFrame -> DataFrame) et utilisables à l'identique en
batch et en Structured Streaming.
"""
from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Final

from pyspark.sql import Column, DataFrame
from pyspark.sql import functions as F
from pyspark.sql.types import StringType, StructField, StructType

# --------------------------------------------------------------------------- #
# Schéma des messages JSON de tickets.raw
# --------------------------------------------------------------------------- #
TICKET_SCHEMA: Final[StructType] = StructType(
    [
        StructField("ticket_id", StringType(), True),
        StructField("customer_id", StringType(), True),
        StructField("created_at", StringType(), True),
        StructField("message", StringType(), True),
        StructField("channel", StringType(), True),
        StructField("language", StringType(), True),
        StructField("product", StringType(), True),
        StructField("status", StringType(), True),
    ]
)

REQUIRED_COLUMNS: Final[tuple[str, ...]] = ("ticket_id", "message", "created_at")

# Suppression des accents avant comparaison : "Paiement échoué" == "paiement echoue".
_ACCENTED: Final[str] = "àâäáãçéèêëíìîïñóòôöõúùûüýÿ"
_PLAIN: Final[str] = "aaaaaceeeeiiiinooooouuuuyy"
assert len(_ACCENTED) == len(_PLAIN)


def normalize_text(column: Column) -> Column:
    """Minuscules, espaces retirés, accents supprimés (pour les règles uniquement)."""
    return F.translate(F.lower(F.trim(column)), _ACCENTED, _PLAIN)


# --------------------------------------------------------------------------- #
# Règles de classification (l'ordre définit la priorité : première règle gagnante).
# Mots-clés en minuscules et SANS accents (le texte est normalisé avant test).
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class Rule:
    """Associe un libellé à une liste de mots entiers (insensible à la casse)."""

    label: str
    keywords: tuple[str, ...]

    @property
    def pattern(self) -> str:
        # \b évite les faux positifs : "down" ne doit pas matcher "download".
        alternatives = "|".join(re.escape(word) for word in self.keywords)
        return rf"\b(?:{alternatives})\b"


CATEGORY_RULES: Final[tuple[Rule, ...]] = (
    Rule("payment", (
        "payment", "payments", "charge", "charged", "charges", "transaction",
        "transactions", "refund", "refunds",
        "paiement", "paiements", "paye", "payee", "debite", "debitee", "debit",
        "remboursement", "remboursements", "rembourser", "prelevement", "prelevements",
    )),
    Rule("account", (
        "account", "login", "password", "access", "profile",
        "compte", "connexion", "connecter", "mot de passe", "acces", "profil",
        "identifiant",
    )),
    Rule("subscription", (
        "subscription", "plan", "billing",
        "abonnement", "forfait", "facturation", "facture", "factures",
    )),
    Rule("technical", (
        "application", "app", "slow", "slowly", "crash", "crashes", "crashed",
        "bug", "bugs", "error", "errors", "unavailable", "down", "outage",
        "lent", "lente", "lentement", "lenteur", "plante", "plantage",
        "erreur", "erreurs", "panne", "indisponible", "bloque",
    )),
)
DEFAULT_CATEGORY: Final[str] = "other"

SENTIMENT_RULES: Final[tuple[Rule, ...]] = (
    Rule("negative", (
        "unavailable", "failed", "failure", "demand", "twice", "down", "lost",
        "cannot", "error", "slow", "slowly",
        "indisponible", "echoue", "echec", "impossible", "probleme", "panne",
        "perdu", "lent", "lente", "lentement", "erreur", "plante", "bloque",
        "deux fois", "decu", "mauvais",
    )),
    Rule("positive", (
        "good", "great", "excellent", "thanks", "thank",
        "merci", "parfait", "super", "genial",
    )),
)
DEFAULT_SENTIMENT: Final[str] = "neutral"

PRIORITY_RULES: Final[tuple[Rule, ...]] = (
    Rule("high", (
        "urgent", "urgently", "immediate", "immediately", "unavailable", "down",
        "lost",
        "urgence", "immediat", "immediatement", "indisponible", "panne", "perdu",
    )),
)
DEFAULT_PRIORITY: Final[str] = "normal"


def _classify(text: Column, rules: Sequence[Rule], default: str) -> Column:
    """Construit une expression CASE WHEN à partir d'une liste ordonnée de règles."""
    normalized = normalize_text(text)
    expression: Column | None = None
    for rule in rules:
        condition = normalized.rlike(rule.pattern)
        expression = (
            F.when(condition, F.lit(rule.label))
            if expression is None
            else expression.when(condition, F.lit(rule.label))
        )
    if expression is None:
        return F.lit(default)
    return expression.otherwise(F.lit(default))


def classify_category(text: Column) -> Column:
    return _classify(text, CATEGORY_RULES, DEFAULT_CATEGORY)


# Contrat d'un classifieur de sentiment : reçoit la colonne de message (texte brut,
# espaces retirés) et renvoie une colonne "positive" | "neutral" | "negative".
SentimentClassifier = Callable[[Column], Column]


def classify_sentiment(text: Column) -> Column:
    """Baseline à règles ; implémentation par défaut de SentimentClassifier."""
    return _classify(text, SENTIMENT_RULES, DEFAULT_SENTIMENT)


def classify_priority(text: Column) -> Column:
    return _classify(text, PRIORITY_RULES, DEFAULT_PRIORITY)


# --------------------------------------------------------------------------- #
# Validation
# --------------------------------------------------------------------------- #
def _require_columns(dataframe: DataFrame) -> None:
    missing = [name for name in REQUIRED_COLUMNS if name not in dataframe.columns]
    if missing:
        raise ValueError(f"Colonnes obligatoires manquantes : {missing}")


def _parse_timestamp(column: Column) -> Column:
    """Convertit en timestamp ; renvoie NULL (sans exception) si la valeur est invalide.

    Spark 4 active le mode ANSI par défaut : ``to_timestamp`` y lève une erreur
    sur une date mal formée, d'où l'usage de ``try_to_timestamp`` (Spark >= 3.5).
    """
    parser = getattr(F, "try_to_timestamp", F.to_timestamp)
    return parser(column)


def _is_valid() -> Column:
    """Un ticket est valide s'il a un id, un message non vide et une date lisible."""
    condition = (
        F.col("ticket_id").isNotNull()
        & (F.length(F.trim(F.col("message"))) > 0)
        & _parse_timestamp(F.col("created_at")).isNotNull()
    )
    # Garantit un booléen non nul, donc ~condition est toujours fiable.
    return F.coalesce(condition, F.lit(False))


def extract_invalid_tickets(dataframe: DataFrame) -> DataFrame:
    """Retourne les lignes rejetées, telles quelles, pour envoi vers tickets.dlq."""
    _require_columns(dataframe)
    return dataframe.filter(~_is_valid())


# --------------------------------------------------------------------------- #
# Transformation principale
# --------------------------------------------------------------------------- #
def transform_tickets(
    dataframe: DataFrame,
    sentiment_classifier: SentimentClassifier = classify_sentiment,
) -> DataFrame:
    """Nettoie, valide et enrichit les tickets.

    ``sentiment_classifier`` permet de substituer un modèle NLP à la baseline à
    règles sans modifier le reste du pipeline.

    Colonnes ajoutées : ``category``, ``sentiment``, ``priority``, ``processed_at``.
    """
    _require_columns(dataframe)

    return (
        dataframe.filter(_is_valid())
        .withColumn("message", F.trim(F.col("message")))
        .withColumn("created_at", _parse_timestamp(F.col("created_at")))
        .withColumn("category", classify_category(F.col("message")))
        .withColumn("sentiment", sentiment_classifier(F.col("message")))
        .withColumn("priority", classify_priority(F.col("message")))
        .withColumn("processed_at", F.current_timestamp())
    )