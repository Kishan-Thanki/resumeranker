# syntax=docker/dockerfile:1

FROM ghcr.io/astral-sh/uv:0.13.7@sha256:96f40d3904aad8d0bd010539001d36c8e2188b981e1334471a90c4a1d93bb490 AS uv

FROM python:3.15.3-slim-trixie@sha256:0f67aa500f18586fe4e9bb124c4431661e28e5254fddab76027fc8b8fc751b8a

COPY --from=uv /uv /bin/uv

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONFAULTHANDLER=1 \
    UV_PYTHON_DOWNLOADS=0 \
    CONSOLE_HOST=0.0.0.0 \
    CONSOLE_PORT=8501 \
    PYTHONPATH=/app/src \
    HOME=/tmp

WORKDIR /app

COPY requirements-docker.txt /tmp/requirements.txt
COPY wheelhouse/ /tmp/wheelhouse/

# Install dependencies without accessing PyPI.
RUN uv pip install \
    --system \
    --no-index \
    --find-links=/tmp/wheelhouse \
    -r /tmp/requirements.txt \
    && uv pip check --system \
    && rm -rf /tmp/wheelhouse /tmp/requirements.txt

COPY src/ /app/src/

RUN groupadd --system --gid 10001 appuser \
    && useradd --system --uid 10001 --gid appuser \
       --no-create-home --shell /bin/false appuser

USER 10001:10001

EXPOSE 8501

ENTRYPOINT ["python", "-m", "console.main"]
