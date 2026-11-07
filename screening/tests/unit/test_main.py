# =============================================================================
# AI-ASSISTED TEST FILE
# Generated with AI coding assistance.
# Do not modify directly. Update the corresponding test-generation instructions
# and regenerate this file when changes are required.
# =============================================================================

from __future__ import annotations

import inspect
import runpy
from pathlib import Path
from unittest.mock import Mock

import pytest

import screening.main as main_module
from screening.grpc import server as server_module
from screening.observability import logging as logging_module


def test_main_initializes_logging_before_starting_server(
    monkeypatch,
) -> None:
    events = []

    async def fake_serve() -> None:
        return None

    def fake_setup_logging() -> None:
        events.append("logging")

    def fake_run(coroutine) -> None:
        events.append("asyncio.run")
        assert inspect.iscoroutine(coroutine)
        coroutine.close()

    monkeypatch.setattr(main_module, "serve", fake_serve)
    monkeypatch.setattr(main_module, "setup_logging", fake_setup_logging)
    monkeypatch.setattr(main_module.asyncio, "run", fake_run)

    main_module.main()

    assert events == ["logging", "asyncio.run"]


def test_main_propagates_asyncio_run_failure(monkeypatch) -> None:
    setup_logging = Mock()

    async def fake_serve() -> None:
        return None

    def failing_run(coroutine) -> None:
        coroutine.close()
        raise RuntimeError("Event loop startup failed")

    monkeypatch.setattr(main_module, "serve", fake_serve)
    monkeypatch.setattr(main_module, "setup_logging", setup_logging)
    monkeypatch.setattr(main_module.asyncio, "run", failing_run)

    with pytest.raises(
        RuntimeError,
        match="Event loop startup failed",
    ):
        main_module.main()

    setup_logging.assert_called_once_with()


def test_script_entrypoint_invokes_main(monkeypatch) -> None:
    events = []

    async def fake_serve() -> None:
        return None

    def fake_setup_logging() -> None:
        events.append("logging")

    def fake_run(coroutine) -> None:
        events.append("asyncio.run")
        assert inspect.iscoroutine(coroutine)
        coroutine.close()

    monkeypatch.setattr(server_module, "serve", fake_serve)
    monkeypatch.setattr(
        logging_module,
        "setup_logging",
        fake_setup_logging,
    )
    monkeypatch.setattr(main_module.asyncio, "run", fake_run)

    runpy.run_path(
        str(Path(main_module.__file__).resolve()),
        run_name="__main__",
    )

    assert events == ["logging", "asyncio.run"]
