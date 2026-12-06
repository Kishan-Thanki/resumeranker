"""ResumeRanker Console HTTP server entry point."""

from __future__ import annotations

import os

import uvicorn
from dotenv import load_dotenv

from console.observability.logging import setup_logging


def main() -> None:
    """Start the Console HTTP application."""

    load_dotenv()
    setup_logging()

    uvicorn.run(
        "console.api.app:app",
        host=os.getenv("CONSOLE_HOST", "127.0.0.1"),
        port=int(os.getenv("CONSOLE_PORT", "8501")),
        workers=1,
        proxy_headers=False,
    )


if __name__ == "__main__":
    main()
