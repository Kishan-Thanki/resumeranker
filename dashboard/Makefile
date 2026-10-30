
.PHONY: install test coverage coverage-html lint format format-check \
        typecheck audit check serve clean full

full: clean install check

install:
	uv sync --locked --group dev

test:
	uv run pytest -q

coverage:
	uv run pytest -q --cov --cov-branch \
		--cov-report=term-missing

coverage-html:
	uv run pytest -q --cov --cov-branch \
		--cov-report=html
	@echo "Coverage report generated: htmlcov/index.html"

lint:
	uv run ruff check src/ tests/

format:
	uv run ruff format src/ tests/

format-check:
	uv run ruff format --check src/ tests/
	uv run ruff check src/ tests/

typecheck:
	uv run pyright src/ tests/

audit:
	uv run pip-audit

check: lint format-check typecheck audit coverage

serve:
	uv run streamlit run src/dashboard/app.py

clean:
	@find . \
		-type d \( -name ".git" -o -name ".venv" \) -prune -o \
		-type d \( \
			-name "__pycache__" \
			-o -name ".pytest_cache" \
			-o -name ".ruff_cache" \
			-o -name ".mypy_cache" \
			-o -name ".pyright" \
		\) -prune -exec rm -rf {} +

	@find . \
		-type d \( -name ".git" -o -name ".venv" \) -prune -o \
		-type d -name "*.egg-info" -prune -exec rm -rf {} +

	@find . \
		-type d \( -name ".git" -o -name ".venv" \) -prune -o \
		-type f \( \
			-name "*.pyc" \
			-o -name "*.pyo" \
			-o -name ".coverage" \
			-o -name ".coverage.*" \
			-o -name "coverage.xml" \
		\) -delete

	@rm -rf build dist htmlcov
