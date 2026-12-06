"""Bounded, provider-independent rate-limit retries."""

from __future__ import annotations

import asyncio
import logging
import math
from collections.abc import Awaitable, Callable

from litellm import RateLimitError

logger = logging.getLogger(__name__)

_MAX_RETRIES = 2
_INITIAL_DELAY_SECONDS = 5.0
_MAX_DELAY_SECONDS = 30.0


def _retry_after_seconds(exc: RateLimitError) -> float | None:
    """Read a valid numeric Retry-After response header."""
    response = getattr(exc, "response", None)
    headers = getattr(response, "headers", None)

    if headers is None:
        return None

    raw = headers.get("retry-after")

    if raw is None:
        return None

    try:
        delay = float(raw)
    except (TypeError, ValueError):
        return None

    if not math.isfinite(delay) or delay < 0:
        return None

    return delay


async def retry_rate_limit[T](
    operation: Callable[[], Awaitable[T]],
    *,
    max_retries: int = _MAX_RETRIES,
    initial_delay_seconds: float = _INITIAL_DELAY_SECONDS,
    max_delay_seconds: float = _MAX_DELAY_SECONDS,
) -> T:
    """Retry rate-limit errors, never other provider failures."""
    attempt = 0
    while True:
        try:
            return await operation()
        except RateLimitError as exc:
            if attempt >= max_retries:
                raise

            retry_after = _retry_after_seconds(exc)

            if retry_after is not None:
                if retry_after > max_delay_seconds:
                    logger.warning(
                        "Provider Retry-After exceeds configured maximum delay",
                        extra={
                            "retry_after_seconds": retry_after,
                            "max_delay_seconds": max_delay_seconds,
                        },
                    )
                    raise

                delay = retry_after
            else:
                delay = min(
                    initial_delay_seconds * (2**attempt),
                    max_delay_seconds,
                )

            logger.warning(
                "LLM provider rate limit; retrying",
                extra={
                    "retry_attempt": attempt + 1,
                    "retry_delay_seconds": delay,
                },
            )

            await asyncio.sleep(delay)
            attempt += 1
