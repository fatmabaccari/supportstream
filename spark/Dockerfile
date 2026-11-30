# syntax=docker/dockerfile:1

ARG PYTHON_VERSION=3.11
ARG DEBIAN_RELEASE=bookworm

# ============================================================
# STAGE 1 : BUILDER
# Installation Python, dépendances NLP et modèle Hugging Face
# ============================================================

FROM python:${PYTHON_VERSION}-slim-${DEBIAN_RELEASE} AS builder

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /build

# Environnement Python isolé
RUN python -m venv /opt/venv

ENV PATH="/opt/venv/bin:${PATH}"

# Dépendances principales
COPY requirements.txt .

RUN python -m pip install \
    --default-timeout=300 \
    --retries=10 \
    -r requirements.txt

# PyTorch version CPU uniquement
RUN python -m pip install \
    --default-timeout=300 \
    --retries=10 \
    torch \
    --index-url https://download.pytorch.org/whl/cpu

# Dépendances NLP (COPY placé ici pour garder torch en cache)
COPY jobs/requirements-nlp.txt .

RUN python -m pip install \
    --default-timeout=300 \
    --retries=10 \
    -r requirements-nlp.txt

# Téléchargement du modèle NLP pendant le build
ARG SENTIMENT_MODEL=cardiffnlp/twitter-xlm-roberta-base-sentiment

ENV HF_HOME=/opt/hf-cache \
    SENTIMENT_MODEL=${SENTIMENT_MODEL}

RUN python -c "from transformers import pipeline; pipeline('sentiment-analysis', model='${SENTIMENT_MODEL}')"


# ============================================================
# STAGE 2 : RUNTIME
# Java, environnement Python, modèle, connecteur Kafka et code
# ============================================================

FROM python:${PYTHON_VERSION}-slim-${DEBIAN_RELEASE} AS runtime

ARG SENTIMENT_MODEL=cardiffnlp/twitter-xlm-roberta-base-sentiment

LABEL org.opencontainers.image.title="supportstream-spark" \
      org.opencontainers.image.description="Spark Structured Streaming: Kafka to NLP to MongoDB"

# Installation de Java 17 et des outils nécessaires à Spark
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
    openjdk-17-jre-headless \
    procps \
 && rm -rf /var/lib/apt/lists/*

ENV JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64

# Utilisateur non-root
RUN useradd --system \
    --create-home \
    --uid 1000 \
    --shell /usr/sbin/nologin \
    spark

# Récupération de l'environnement Python du builder
COPY --from=builder /opt/venv /opt/venv

# Connecteur Kafka pour Spark 3.5.x (le paquet pip pyspark ne l'inclut pas)
ARG MAVEN=https://repo1.maven.org/maven2
ARG SPARK_JARS=/opt/venv/lib/python3.11/site-packages/pyspark/jars/

ADD --chmod=644 ${MAVEN}/org/apache/spark/spark-sql-kafka-0-10_2.12/3.5.8/spark-sql-kafka-0-10_2.12-3.5.8.jar ${SPARK_JARS}
ADD --chmod=644 ${MAVEN}/org/apache/spark/spark-token-provider-kafka-0-10_2.12/3.5.8/spark-token-provider-kafka-0-10_2.12-3.5.8.jar ${SPARK_JARS}
ADD --chmod=644 ${MAVEN}/org/apache/kafka/kafka-clients/3.4.1/kafka-clients-3.4.1.jar ${SPARK_JARS}
ADD --chmod=644 ${MAVEN}/org/apache/commons/commons-pool2/2.11.1/commons-pool2-2.11.1.jar ${SPARK_JARS}

# Récupération du modèle NLP
COPY --from=builder /opt/hf-cache /opt/hf-cache

RUN chmod -R a+rX /opt/hf-cache

# Configuration de l'environnement
ENV PATH="/opt/venv/bin:${JAVA_HOME}/bin:${PATH}" \
    PYSPARK_PYTHON=python \
    PYSPARK_DRIVER_PYTHON=python \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/app \
    HF_HOME=/opt/hf-cache \
    HF_HUB_OFFLINE=1 \
    SENTIMENT_MODEL=${SENTIMENT_MODEL}

WORKDIR /app

# Copie du code applicatif
COPY --chown=spark:spark jobs/ ./jobs/

# Répertoire des checkpoints Spark
RUN mkdir -p /app/checkpoints \
    && chown spark:spark /app/checkpoints

# Exécution sans privilèges root
USER spark

CMD ["python", "-m", "jobs.streaming_job"]