# SupportStream

Plateforme intelligente de supervision et d'assistance au support client,
basée sur une architecture Big Data en temps réel.

## Flux de données

Simulateur → Kafka → Spark Structured Streaming → MongoDB → FastAPI → Dashboard React
                                                              ↘ Qdrant (RAG) ↗

## Stack technique

Python, Apache Kafka, Apache Spark / PySpark, MongoDB, Qdrant,
FastAPI, React, Docker Compose, GitHub Actions, GHCR.

## Structure du dépôt

| Dossier           | Contenu                                   |
|-------------------|-------------------------------------------|
| `simulator/`      | Générateur de tickets (Python)            |
| `spark/`          | Image Docker et jobs PySpark              |
| `backend/`        | API REST FastAPI                          |
| `frontend/`       | Dashboard React                           |
| `infrastructure/` | Configuration des services                |
| `tests/`          | Tests d'intégration                       |
| `docs/`           | Documentation technique                   |
| `.github/workflows/` | Pipelines CI/CD                        |

## Démarrage rapide

À compléter au fil des phases.

## Avancement

- [x] Phase 1 : Préparation
- [ ] Phase 2 : Infrastructure Docker
- [ ] Phase 3 : Simulateur et Kafka
- [ ] Phase 4 : Spark
- [ ] Phase 5 : Agrégations et alertes
- [ ] Phase 6 : Backend FastAPI
- [ ] Phase 7 : Frontend React
- [ ] Phase 8 : Module RAG
- [ ] Phase 9 : CI/CD
- [ ] Phase 10 : Tests globaux et documentation