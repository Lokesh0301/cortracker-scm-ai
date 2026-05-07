# Changelog

All notable changes to CorTracker SCM-AI are documented here.
This project follows [Keep a Changelog](https://keepachangelog.com/) and [Semantic Versioning](https://semver.org/).

---

## [Unreleased]

### Added
- Initial repository scaffold
- FastAPI application with CORS, GZip, and request logging middleware
- `DemandForecastAgent` (LangGraph) with XGBoost + SARIMAX ensemble
- `SupplierRiskAgent` (LangGraph) with ML + LLM ensemble scoring
- Versioned prompt templates for demand analysis and supplier risk
- REST API routes: `/demand/forecast`, `/suppliers/{id}/risk-score`, `/logistics/optimize`, `/inventory`
- Async PostgreSQL connection pool (SQLAlchemy 2.0 + asyncpg)
- Redis caching layer
- Kafka connector stubs for real-time event streaming
- Prometheus custom metrics (forecast confidence, risk scores, LLM latency)
- Grafana dashboard provisioning config
- Multi-stage production Dockerfile (non-root user, health checks)
- `docker-compose.yml` local dev stack (API, Postgres, Redis, Kafka, Prometheus, Grafana)
- GitHub Actions CI (lint, type check, unit tests, docker build)
- GitHub Actions CD (ECR push, ECS rolling deploy, Slack notifications)
- Terraform AWS infrastructure (ECS Fargate, ECR, CloudWatch, SSM)
- Pre-commit hooks (ruff, black, isort, mypy, detect-secrets)
- Unit test suite with pytest-asyncio

---

## [0.1.0] - 2025-06-15

### Added
- Project initialized by CorTracker Engineering team
