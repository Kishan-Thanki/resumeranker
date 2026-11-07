from __future__ import annotations

import asyncio

from screening.grpc.server import serve


def main() -> None:
    """Application entry point."""

    asyncio.run(serve())


if __name__ == "__main__":
    main()
