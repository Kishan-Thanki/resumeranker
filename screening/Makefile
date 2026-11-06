VENV ?= .venv
PYTHON ?= $(VENV)/bin/python
COMMAND ?= $(VENV)/bin/analyze
IMAGE ?= screening:latest
SHARED_DIR ?= ../shared

.PHONY: help proto test test-cov lint format clean run docker-build docker-run

help:
	@echo "Available targets:"
	@echo "  make proto        - Generate Protobuf code through shared Buf configuration"
	@echo "  make test         - Run test suite using virtual environment"
	@echo "  make test-cov     - Run test suite with coverage report"
	@echo "  make lint         - Check code quality with ruff"
	@echo "  make format       - Auto-format application code"
	@echo "  make run          - Run gRPC screening service locally"
	@echo "  make docker-build - Build Docker image"
	@echo "  make docker-run   - Run Docker container"
	@echo "  make clean        - Remove caches and build artifacts"

proto:
	$(MAKE) -C $(SHARED_DIR) generate
	PYTHONPATH=src $(PYTHON) -c "from resumeranker.analysis.v1 import analysis_pb2, analysis_pb2_grpc; print('Screening Protobuf imports: OK')"

test:
	$(PYTHON) -m pytest tests/ -v

test-cov:
	$(PYTHON) -m pytest tests/ --cov=src/screening --cov-report=term-missing

lint:
	$(PYTHON) -m ruff check src/screening/ tests/

format:
	$(PYTHON) -m ruff format src/screening/ tests/

run:
	$(COMMAND)

docker-build:
	docker build -t $(IMAGE) .

docker-run:
	docker run --rm -p 50051:50051 --env-file .env $(IMAGE)

clean:
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.py[cod]" -delete 2>/dev/null || true
	rm -rf .pytest_cache .coverage htmlcov .mypy_cache .ruff_cache dist build
