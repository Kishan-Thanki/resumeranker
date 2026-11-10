from __future__ import annotations

import asyncio

from dotenv import load_dotenv

from screening.grpc.server import serve
from screening.observability.logging import setup_logging


def main() -> None:
    """Application entry point."""

    load_dotenv()
    setup_logging()
    asyncio.run(serve())


if __name__ == "__main__":
    main()
