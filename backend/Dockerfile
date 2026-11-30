# syntax=docker/dockerfile:1
FROM python:3.11-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    HF_HOME=/models

WORKDIR /app

RUN useradd --system --create-home --uid 1000 --shell /usr/sbin/nologin api \
    && mkdir -p /models \
    && chown api:api /models

RUN --mount=type=cache,target=/root/.cache/pip \
    python -m pip install --default-timeout=300 --retries=10 \
    --index-url https://download.pytorch.org/whl/cpu torch

COPY requirements.txt .
RUN --mount=type=cache,target=/root/.cache/pip \
    python -m pip install --default-timeout=300 --retries=10 -r requirements.txt

COPY --chown=api:api app/ ./app/
COPY --chown=api:api knowledge/ ./knowledge/

# ---------- Tests : docker build --target test ----------
FROM base AS test
COPY requirements-dev.txt .
RUN --mount=type=cache,target=/root/.cache/pip \
    python -m pip install --default-timeout=300 --retries=10 -r requirements-dev.txt
COPY --chown=api:api tests/ ./tests/
USER api
CMD ["python", "-m", "pytest", "tests", "-q"]

# ---------- Production (étape par défaut, la dernière) ----------
FROM base AS runtime
USER api
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --start-period=30s --retries=5 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')" || exit 1
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]