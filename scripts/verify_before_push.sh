#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

echo "== Workflow YAML validation =="
python3 scripts/check_workflows.py

echo "== Docker Compose validation =="
IMAGE_TAG=sha-dry-run docker compose -f deploy/docker-compose.yml config > /dev/null

echo "== Analysis Engine tests =="
(cd analysis_engine && uv run python -m pytest -q -m "not e2e")

echo "== Dashboard tests =="
(cd analysis_dashboard && uv run python -m pytest -q)

echo "== Pre-push checks passed =="
