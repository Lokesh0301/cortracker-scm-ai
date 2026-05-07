.PHONY: all setup dev test test-unit test-integration lint format build push migrate clean help

# ── Variables ─────────────────────────────────────────────────────────────────
PYTHON     := python3.11
VENV       := .venv
PIP        := $(VENV)/bin/pip
PYTEST     := $(VENV)/bin/pytest
RUFF       := $(VENV)/bin/ruff
BLACK      := $(VENV)/bin/black
MYPY       := $(VENV)/bin/mypy
IMAGE_NAME := cortracker-scm-ai
ECR_REPO   := $(AWS_ACCOUNT_ID).dkr.ecr.$(AWS_REGION).amazonaws.com/$(IMAGE_NAME)
GIT_SHA    := $(shell git rev-parse --short HEAD)

# ── Default ───────────────────────────────────────────────────────────────────
all: lint test

# ── Setup ─────────────────────────────────────────────────────────────────────
setup: ## Install all dependencies and pre-commit hooks
	$(PYTHON) -m venv $(VENV)
	$(PIP) install --upgrade pip
	$(PIP) install -e ".[dev]"
	$(VENV)/bin/pre-commit install
	@echo "✅  Setup complete. Run 'make dev' to start services."

# ── Local Dev ─────────────────────────────────────────────────────────────────
dev: ## Start local development stack (docker-compose)
	docker compose up --build -d
	@echo "🚀  Services running at http://localhost:8000"
	@echo "📊  Grafana at http://localhost:3000"
	@echo "📨  Kafka UI at http://localhost:8080"

dev-logs: ## Tail logs from all containers
	docker compose logs -f

dev-down: ## Stop local dev stack
	docker compose down

# ── Testing ───────────────────────────────────────────────────────────────────
test: ## Run full test suite with coverage
	$(PYTEST) tests/ -m "not slow"

test-unit: ## Run unit tests only (fast)
	$(PYTEST) tests/unit/ -m "unit" --no-cov -q

test-integration: ## Run integration tests (requires running services)
	$(PYTEST) tests/integration/ -m "integration"

test-slow: ## Run all tests including slow ones
	$(PYTEST) tests/

# ── Code Quality ──────────────────────────────────────────────────────────────
lint: ## Lint with ruff and type-check with mypy
	$(RUFF) check src/ tests/
	$(MYPY) src/

format: ## Auto-format with black and isort
	$(BLACK) src/ tests/
	$(VENV)/bin/isort src/ tests/

format-check: ## Check formatting without modifying files (for CI)
	$(BLACK) --check src/ tests/
	$(VENV)/bin/isort --check-only src/ tests/

# ── Docker ────────────────────────────────────────────────────────────────────
build: ## Build production Docker image
	docker build \
		-f infra/docker/Dockerfile \
		-t $(IMAGE_NAME):$(GIT_SHA) \
		-t $(IMAGE_NAME):latest \
		.
	@echo "🐳  Built $(IMAGE_NAME):$(GIT_SHA)"

push: build ## Push image to ECR
	aws ecr get-login-password --region $(AWS_REGION) | \
		docker login --username AWS --password-stdin $(ECR_REPO)
	docker tag $(IMAGE_NAME):$(GIT_SHA) $(ECR_REPO):$(GIT_SHA)
	docker tag $(IMAGE_NAME):latest $(ECR_REPO):latest
	docker push $(ECR_REPO):$(GIT_SHA)
	docker push $(ECR_REPO):latest
	@echo "📦  Pushed to ECR: $(ECR_REPO):$(GIT_SHA)"

# ── Database ──────────────────────────────────────────────────────────────────
migrate: ## Run Alembic database migrations
	$(VENV)/bin/alembic upgrade head

migrate-rollback: ## Rollback last migration
	$(VENV)/bin/alembic downgrade -1

migrate-new: ## Create a new migration (usage: make migrate-new MSG="add supplier table")
	$(VENV)/bin/alembic revision --autogenerate -m "$(MSG)"

# ── Cleanup ───────────────────────────────────────────────────────────────────
clean: ## Remove containers, volumes, and build artifacts
	docker compose down -v --remove-orphans
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete
	rm -rf .coverage htmlcov/ coverage.xml dist/ .mypy_cache/ .ruff_cache/
	@echo "🧹  Cleaned up."

# ── Help ──────────────────────────────────────────────────────────────────────
help: ## Show this help message
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'
