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

import pytest

import screening.main as main_module
from screening.grpc import server as server_module


def test_main_runs_serve_with_asyncio() -> None:
    async def fake_serve() -> None:
        return None

    captured = []

    def fake_run(coroutine) -> None:
        captured.append(coroutine)
        coroutine.close()

    original_serve = main_module.serve
    original_run = main_module.asyncio.run

    try:
        main_module.serve = fake_serve
        main_module.asyncio.run = fake_run

        main_module.main()

        assert len(captured) == 1
        assert inspect.iscoroutine(captured[0])
        assert captured[0].cr_code.co_name == "fake_serve"
    finally:
        main_module.serve = original_serve
        main_module.asyncio.run = original_run


def test_main_propagates_asyncio_run_failure(monkeypatch) -> None:
    async def fake_serve() -> None:
        return None

    def failing_run(coroutine) -> None:
        coroutine.close()
        raise RuntimeError("Event loop startup failed")

    monkeypatch.setattr(main_module, "serve", fake_serve)
    monkeypatch.setattr(main_module.asyncio, "run", failing_run)

    with pytest.raises(
        RuntimeError,
        match="Event loop startup failed",
    ):
        main_module.main()


def test_script_entrypoint_invokes_main(monkeypatch) -> None:
    async def fake_serve() -> None:
        return None

    captured = []

    def fake_run(coroutine) -> None:
        captured.append(coroutine)
        coroutine.close()

    monkeypatch.setattr(server_module, "serve", fake_serve)
    monkeypatch.setattr(main_module.asyncio, "run", fake_run)

    runpy.run_path(
        str(Path(main_module.__file__).resolve()),
        run_name="__main__",
    )

    assert len(captured) == 1
    assert inspect.iscoroutine(captured[0])
