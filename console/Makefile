VENV ?= .venv
PYTHON ?= $(VENV)/bin/python
STREAMLIT ?= $(VENV)/bin/streamlit
IMAGE ?= console:latest

.PHONY: help test test-cov lint typecheck format run docker-build docker-run clean

help:
	@echo "Available targets:"
	@echo "  make test         - Run test suite using virtual environment"
	@echo "  make test-cov     - Run test suite with coverage report"
	@echo "  make lint         - Check code quality with ruff"
	@echo "  make typecheck    - Run static type checking using mypy"
	@echo "  make format       - Auto-format application code"
	@echo "  make run          - Run Streamlit console locally"
	@echo "  make docker-build - Build Docker image"
	@echo "  make docker-run   - Run Docker container locally"
	@echo "  make clean        - Remove caches and build artifacts"

test:
	$(PYTHON) -m pytest tests/ -v

test-cov:
	$(PYTHON) -m pytest tests/ --cov=src/console --cov-branch --cov-report=term-missing

lint:
	$(PYTHON) -m ruff check src/console/ tests/

typecheck:
	$(PYTHON) -m mypy

format:
	$(PYTHON) -m ruff format src/console/ tests/

run:
	$(COMMAND)

docker-build:
	docker build -t $(IMAGE) .

docker-run:
	docker run --rm -p 127.0.0.1:8501:8501 --env-file .env $(IMAGE)

clean:
	find src tests -type d -name "__pycache__" -prune -exec rm -rf {} +
	find src tests -type f \( -name "*.pyc" -o -name "*.pyo" \) -delete
	rm -rf .pytest_cache .coverage .coverage.* htmlcov .mypy_cache .ruff_cache dist build
