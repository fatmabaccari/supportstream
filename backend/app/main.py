import logging
import os
import re
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pymongo.errors import PyMongoError
from qdrant_client.http.exceptions import (
    ResponseHandlingException,
    UnexpectedResponse,
)

from app.database import check_database, close_client
from app.rag.qdrant import get_client
from app.routers import alerts, metrics, rag, tickets

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
APP_ENV = os.getenv("APP_ENV", "development")
APP_VERSION = os.getenv("APP_VERSION", "1.0.0")
IS_PRODUCTION = APP_ENV == "production"

REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9._-]{8,64}$")
QUIET_PATHS = {"/health", "/health/live"}  # évite de noyer les journaux

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
for noisy in ("httpx", "httpx2", "huggingface_hub", "sentence_transformers"):
    logging.getLogger(noisy).setLevel(logging.WARNING)
LOGGER = logging.getLogger("supportstream.api")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    LOGGER.info("Démarrage de l'API (env=%s, version=%s)", APP_ENV, APP_VERSION)
    try:
        from app.rag.embeddings import get_model

        get_model()
        LOGGER.info("Modèle d'embeddings chargé.")
    except Exception:
        LOGGER.exception("Préchargement impossible : chargement à la demande.")
    yield
    close_client()
    LOGGER.info("Arrêt de l'API")


app = FastAPI(
    title="SupportStream API",
    description="Real-time intelligent customer support analytics",
    version=APP_VERSION,
    lifespan=lifespan,
    # Documentation interactive désactivée en production
    docs_url=None if IS_PRODUCTION else "/docs",
    redoc_url=None if IS_PRODUCTION else "/redoc",
    openapi_url=None if IS_PRODUCTION else "/openapi.json",
)

# CORS uniquement si CORS_ORIGINS est défini (inutile derrière nginx, même origine).
cors_origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()]
if cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID"],
    )


# ---------------------------------------------------------------------------
# Middleware : identifiant de requête, journal d'accès, en-têtes de sécurité
# ---------------------------------------------------------------------------
@app.middleware("http")
async def request_context(request: Request, call_next):
    incoming = request.headers.get("X-Request-ID", "")
    # Un identifiant fourni par le client n'est accepté que s'il est sûr
    request.state.request_id = (
        incoming if REQUEST_ID_PATTERN.match(incoming) else uuid.uuid4().hex
    )
    started = time.perf_counter()
    status_code = 500
    try:
        response = await call_next(request)
        status_code = response.status_code
        response.headers["X-Request-ID"] = request.state.request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response
    finally:
        if request.url.path not in QUIET_PATHS:
            LOGGER.info(
                "request_id=%s method=%s path=%s status=%d latency_ms=%d",
                request.state.request_id,
                request.method,
                request.url.path,
                status_code,
                int((time.perf_counter() - started) * 1000),
            )


# ---------------------------------------------------------------------------
# Routes métier
# ---------------------------------------------------------------------------
app.include_router(tickets.router)
app.include_router(metrics.router)
app.include_router(alerts.router)
app.include_router(rag.router)


# ---------------------------------------------------------------------------
# Gestion centralisée des erreurs (format unique, avec request_id)
# ---------------------------------------------------------------------------
def error_response(request: Request, status_code: int, detail: str) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={
            "detail": detail,
            "request_id": getattr(request.state, "request_id", None),
        },
    )


@app.exception_handler(PyMongoError)
async def mongo_error_handler(request: Request, error: PyMongoError):
    LOGGER.error("MongoDB error: %s", error)
    return error_response(request, 503, "Database unavailable.")


@app.exception_handler(ResponseHandlingException)
@app.exception_handler(UnexpectedResponse)
async def qdrant_error_handler(request: Request, error: Exception):
    LOGGER.error("Qdrant error: %s", error)
    return error_response(request, 503, "Knowledge base unavailable.")


@app.exception_handler(Exception)
async def unhandled_error_handler(request: Request, error: Exception):
    LOGGER.exception("Unhandled error: %s", error)
    return error_response(request, 500, "Internal server error.")

# ---------------------------------------------------------------------------
# Sondes de santé
# ---------------------------------------------------------------------------
def _probe(check) -> dict:
    try:
        check()
        return {"status": "up"}
    except (PyMongoError, OSError, TimeoutError) as error:
        LOGGER.warning("Sonde en échec : %s", error)
        return {"status": "down"}


@app.get("/health/live", tags=["System"])
def liveness():
    """Le processus répond. Aucune dépendance vérifiée."""
    return {"status": "alive"}


@app.get("/health", tags=["System"])
def health():
    """Santé de l'API (compatible avec le healthcheck Docker) : MongoDB requis."""
    if _probe(check_database)["status"] != "up":
        return JSONResponse(
            status_code=503, content={"status": "degraded", "database": False}
        )
    return {"status": "ok", "database": True}


@app.get("/health/ready", tags=["System"])
def readiness():
    """Détail par composant. MongoDB est critique, Qdrant dégrade seulement le RAG."""
    mongo = _probe(check_database)
    qdrant = _probe(lambda: get_client().get_collections())

    if mongo["status"] != "up":
        status, code = "unavailable", 503
    elif qdrant["status"] != "up":
        status, code = "degraded", 200
    else:
        status, code = "ok", 200

    return JSONResponse(
        status_code=code,
        content={"status": status, "components": {"mongodb": mongo, "qdrant": qdrant}},
    )


@app.get("/", tags=["System"])
def root():
    return {"application": "SupportStream", "version": APP_VERSION}