# syntax=docker/dockerfile:1

FROM ghcr.io/astral-sh/uv:0.13.13@sha256:b22461f453ec935bce4a4c3f81f6a0b108868936a28d19ba268187a561bb27af AS uv

FROM python:3.12.16-slim-trixie@sha256:5e2bdb1b0d542d5039cffb8181c65930093949194a65c365dfb1b0fe13a4fa5b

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
