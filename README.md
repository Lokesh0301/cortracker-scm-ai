# 🏭 CorTracker SCM-AI

> **AI-Powered Supply Chain Management Platform** — Demand forecasting, supplier risk scoring, and logistics optimization powered by LLMs and ML pipelines.

[![CI](https://github.com/cortracker/cortracker-scm-ai/actions/workflows/ci.yml/badge.svg)](https://github.com/cortracker/cortracker-scm-ai/actions/workflows/ci.yml)
[![CD](https://github.com/cortracker/cortracker-scm-ai/actions/workflows/cd.yml/badge.svg)](https://github.com/cortracker/cortracker-scm-ai/actions/workflows/cd.yml)
[![codecov](https://codecov.io/gh/cortracker/cortracker-scm-ai/branch/main/graph/badge.svg)](https://codecov.io/gh/cortracker/cortracker-scm-ai)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

---

## 📐 Architecture Overview

```
┌────────────────────────────────────────────────────────────────┐
│                        API Gateway (FastAPI)                    │
│          /demand-forecast  /supplier-risk  /logistics           │
└────────────────────────┬───────────────────────────────────────┘
                         │
          ┌──────────────┼──────────────┐
          ▼              ▼              ▼
  ┌───────────────┐ ┌──────────────┐ ┌─────────────────────┐
  │ Demand        │ │ Supplier     │ │ Logistics           │
  │ Forecast      │ │ Risk Agent   │ │ Optimizer Agent     │
  │ Agent (LLM)   │ │ (LLM + ML)   │ │ (LLM + Heuristics)  │
  └──────┬────────┘ └──────┬───────┘ └──────────┬──────────┘
         │                 │                     │
         └─────────────────┼─────────────────────┘
                           ▼
              ┌────────────────────────┐
              │   Inference Pipeline    │
              │  Feature Engineering   │
              │  Data Ingestion Layer  │
              └────────────────────────┘
                           │
          ┌────────────────┼────────────────┐
          ▼                ▼                ▼
    ┌──────────┐    ┌──────────┐    ┌──────────────┐
    │ Kafka    │    │ S3 /     │    │ PostgreSQL    │
    │ Streams  │    │ Data Lake│    │ + Redis Cache │
    └──────────┘    └──────────┘    └──────────────┘
```

## 🚀 Core AI Capabilities

| Module | Description | Model |
|--------|-------------|-------|
| **Demand Forecasting** | Predicts SKU-level demand using historical data + external signals | GPT-4o + Time-series ML |
| **Supplier Risk Scoring** | Scores suppliers on reliability, lead time, and financial health | LLM + Gradient Boosting |
| **Logistics Optimization** | Route and carrier selection via LLM-powered reasoning | GPT-4o + OR-Tools |
| **Anomaly Detection** | Real-time supply chain disruption alerts | Isolation Forest + LLM |

---

## 📦 Tech Stack

- **API**: FastAPI, Pydantic v2, Uvicorn
- **AI/LLM**: OpenAI GPT-4o, LangChain, LangGraph
- **ML**: scikit-learn, XGBoost, statsmodels
- **Data**: Apache Kafka, AWS S3, PostgreSQL, Redis
- **Infra**: Docker, Terraform, AWS ECS Fargate
- **Observability**: Prometheus, Grafana, OpenTelemetry
- **CI/CD**: GitHub Actions, ECR, ECS rolling deployments

---

## 🛠️ Local Development

### Prerequisites
- Python 3.11+
- Docker & Docker Compose
- AWS CLI (configured)
- `make`

### Setup

```bash
# Clone the repo
git clone https://github.com/cortracker/cortracker-scm-ai.git
cd cortracker-scm-ai

# Run setup (creates venv, installs deps, sets up pre-commit)
make setup

# Copy and configure environment variables
cp .env.example .env
# Edit .env with your credentials

# Start all services locally
make dev
```

### Available Make targets

```bash
make setup        # Install dependencies and pre-commit hooks
make dev          # Start local services via docker-compose
make test         # Run full test suite
make test-unit    # Run unit tests only
make lint         # Run ruff + mypy
make format       # Auto-format with black + isort
make build        # Build Docker image
make migrate      # Run DB migrations
make clean        # Remove containers and volumes
```

---

## 📁 Project Structure

```
cortracker-scm-ai/
├── .github/                    # GitHub Actions CI/CD + templates
│   ├── workflows/
│   │   ├── ci.yml              # Lint, test, coverage on every PR
│   │   ├── cd.yml              # Build, push to ECR, deploy to ECS
│   │   └── pr-checks.yml       # PR title validation, size checks
│   └── ISSUE_TEMPLATE/
├── src/
│   ├── api/                    # FastAPI application layer
│   │   ├── routes/             # Route handlers per domain
│   │   └── middleware/         # Auth, logging, rate limiting
│   ├── ai/                     # AI/ML core
│   │   ├── agents/             # LangGraph agentic workflows
│   │   ├── pipelines/          # Data → feature → inference
│   │   ├── models/             # ML model wrappers
│   │   └── prompts/            # Versioned prompt templates
│   ├── core/                   # Config, DB, cache, exceptions
│   ├── data/                   # Schemas, Kafka/S3 connectors
│   └── utils/                  # Logger, metrics helpers
├── tests/
│   ├── unit/                   # Fast, isolated unit tests
│   └── integration/            # End-to-end API + DB tests
├── infra/
│   ├── terraform/              # AWS infra as code
│   └── docker/                 # Dockerfiles
├── configs/                    # Environment-specific YAML configs
├── docs/                       # Architecture, API, deployment docs
├── scripts/                    # setup.sh, migrate.sh
├── docker-compose.yml          # Local dev stack
├── docker-compose.prod.yml     # Production-like compose
├── pyproject.toml              # Python project config
├── Makefile                    # Developer task runner
└── .pre-commit-config.yaml     # Code quality hooks
```

---

## 🔑 Environment Variables

See [`.env.example`](.env.example) for a full list. Key variables:

| Variable | Description |
|----------|-------------|
| `OPENAI_API_KEY` | OpenAI API key for LLM calls |
| `DATABASE_URL` | PostgreSQL connection string |
| `REDIS_URL` | Redis connection string |
| `KAFKA_BOOTSTRAP_SERVERS` | Kafka broker addresses |
| `AWS_REGION` | AWS region for S3/ECS |
| `S3_BUCKET_NAME` | S3 bucket for data lake |

---

## 🧪 Testing

```bash
# All tests with coverage
make test

# Unit tests only (fast feedback)
make test-unit

# Integration tests (requires running services)
docker-compose up -d
make test-integration
```

Coverage reports are uploaded to [Codecov](https://codecov.io/gh/cortracker/cortracker-scm-ai) on every CI run.

---

## 🚢 Deployment

Deployments are fully automated via GitHub Actions:

- **`main` branch** → deploys to **production** (ECS Fargate, us-east-1)
- **`staging` branch** → deploys to **staging**
- **Feature branches** → CI only (no deploy)

See [`docs/deployment.md`](docs/deployment.md) for manual deployment steps and rollback procedures.

---

## 📄 License

MIT © [CorTracker](https://github.com/cortracker)
