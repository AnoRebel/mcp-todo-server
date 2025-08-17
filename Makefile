.PHONY: help install install-dev test lint format clean docker-build docker-run check-deps sync

help:
	@echo "Available commands:"
	@echo "  install         Install production dependencies with uv"
	@echo "  install-dev     Install development dependencies with uv"
	@echo "  sync           Sync dependencies with uv.lock"
	@echo "  test           Run tests with coverage"
	@echo "  lint           Run linters (ruff, mypy, bandit)"
	@echo "  format         Format code with black and ruff"
	@echo "  check-deps     Check for dependency vulnerabilities"
	@echo "  clean          Clean up temporary files"
	@echo "  docker-build   Build Docker image"
	@echo "  docker-run     Run with Docker Compose"

install:
	uv sync --no-dev

install-dev:
	uv sync

sync:
	uv sync --frozen

test:
	uv run pytest tests/ -v --cov=. --cov-report=html --cov-report=term

test-unit:
	uv run pytest tests/ -v -m "unit"

test-integration:
	uv run pytest tests/ -v -m "integration"

test-fast:
	uv run pytest tests/ -v -m "not slow"

lint:
	uv run ruff check .
	uv run mypy .
	uv run bandit -r . -f json -o bandit-report.json || true

format:
	uv run black .
	uv run ruff --fix .

check-deps:
	uv run safety check
	uv pip audit

clean:
	rm -rf __pycache__ */__pycache__ .pytest_cache .coverage htmlcov/ .ruff_cache
	rm -rf build/ dist/ *.egg-info/
	find . -name "*.pyc" -delete
	find . -name "*.pyo" -delete
	find . -name "*.orig" -delete

docker-build:
	docker build -t mcp-todo-server .

docker-run:
	docker-compose up -d

docker-run-db:
	docker-compose --profile database up -d

# Development commands
dev-setup: install-dev
	uv run pre-commit install

dev-run:
	uv run python server.py

dev-run-debug:
	MCP_LOG_LEVEL=DEBUG uv run python server.py

# CI/CD commands
ci-test: sync test lint check-deps

# Release commands
build:
	uv build

publish:
	uv publish

# Database commands
db-upgrade:
	uv run alembic upgrade head

db-migrate:
	uv run alembic revision --autogenerate -m "$(message)"
