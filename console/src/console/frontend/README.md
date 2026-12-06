# ResumeRanker Frontend

The ResumeRanker Console uses vanilla HTML, CSS, and JavaScript,
served by FastAPI.

## Architecture

- Frontend: HTML, CSS, JavaScript
- HTTP API: FastAPI
- Analysis backend: Screening via gRPC
- Privacy notice: Served by GET /api/terms
- Analysis requests: POST /api/analyze
- Health endpoint: GET /api/health

The frontend has no Node.js or Streamlit dependency.

## Development

From the console directory:

    uv sync
    uv run python -m console.main

The default local address is http://127.0.0.1:8501.

## Security

The Console enforces consent, upload limits, rate limits,
and bounded analysis concurrency.

Uploaded documents are processed through the Screening service.
The frontend does not provide persistent report storage.

Do not expose the application publicly without reviewing
reverse-proxy configuration, resource limits, privacy claims,
and deployment-specific security controls.
