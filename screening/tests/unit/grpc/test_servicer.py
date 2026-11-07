# =============================================================================
# AI-ASSISTED TEST FILE
# Generated with AI coding assistance.
# Do not modify directly. Update the corresponding test-generation instructions
# and regenerate this file when changes are required.
# =============================================================================

from __future__ import annotations

import asyncio
from typing import cast
from unittest.mock import Mock
from uuid import UUID

import grpc
import pytest

from resumeranker.analysis.v1 import analysis_pb2
from screening.grpc import servicer as servicer_module
from screening.grpc.servicer import AnalysisEngineServicer
from screening.observability.request_context import request_id_var

_UNSET = object()


def _make_context() -> grpc.aio.ServicerContext:
    return cast(grpc.aio.ServicerContext, Mock())


def test_request_context_is_available_and_restored() -> None:
    previous = request_id_var.get(_UNSET)

    request_id = "request-123"

    token = request_id_var.set(request_id)

    try:
        assert request_id_var.get() == request_id
    finally:
        request_id_var.reset(token)

    assert request_id_var.get(_UNSET) is previous


@pytest.mark.asyncio
async def test_analyze_returns_not_implemented_response(
    monkeypatch,
) -> None:
    info = Mock()
    warning = Mock()

    monkeypatch.setattr(servicer_module.logger, "info", info)
    monkeypatch.setattr(servicer_module.logger, "warning", warning)

    previous = request_id_var.get(_UNSET)

    request = analysis_pb2.AnalyzeRequest(
        request_id="request-123",
    )

    response = await AnalysisEngineServicer().Analyze(
        request,
        _make_context(),
    )

    assert response.WhichOneof("outcome") == "error"
    assert response.request_id == "request-123"
    assert response.error.code == "NOT_IMPLEMENTED"
    assert response.error.message == ("Analysis processing is not implemented yet.")
    assert response.error.retryable is False

    info.assert_called_once_with(
        "Received gRPC Analyze request",
        extra={"request_id": "request-123"},
    )

    warning.assert_called_once_with(
        "Analysis processing is not implemented yet",
        extra={"request_id": "request-123"},
    )

    assert request_id_var.get(_UNSET) is previous


@pytest.mark.asyncio
async def test_analyze_generates_request_id_when_missing(
    monkeypatch,
) -> None:
    info = Mock()
    warning = Mock()

    generated_id = "12345678123456781234567812345678"

    monkeypatch.setattr(servicer_module.logger, "info", info)
    monkeypatch.setattr(servicer_module.logger, "warning", warning)
    monkeypatch.setattr(
        servicer_module,
        "uuid4",
        lambda: UUID(generated_id),
    )

    response = await AnalysisEngineServicer().Analyze(
        analysis_pb2.AnalyzeRequest(),
        _make_context(),
    )

    assert response.request_id == generated_id
    assert response.WhichOneof("outcome") == "error"

    info.assert_called_once_with(
        "Received gRPC Analyze request",
        extra={"request_id": generated_id},
    )

    warning.assert_called_once_with(
        "Analysis processing is not implemented yet",
        extra={"request_id": generated_id},
    )


@pytest.mark.asyncio
async def test_analyze_generates_request_id_for_empty_string(
    monkeypatch,
) -> None:
    generated_id = "12345678123456781234567812345678"

    monkeypatch.setattr(
        servicer_module,
        "uuid4",
        lambda: UUID(generated_id),
    )

    response = await AnalysisEngineServicer().Analyze(
        analysis_pb2.AnalyzeRequest(request_id=""),
        _make_context(),
    )

    assert response.request_id == generated_id


@pytest.mark.asyncio
async def test_analyze_propagates_cancellation(monkeypatch) -> None:
    info = Mock()
    warning = Mock(side_effect=asyncio.CancelledError)

    monkeypatch.setattr(servicer_module.logger, "info", info)
    monkeypatch.setattr(servicer_module.logger, "warning", warning)

    previous = request_id_var.get(_UNSET)

    with pytest.raises(asyncio.CancelledError):
        await AnalysisEngineServicer().Analyze(
            analysis_pb2.AnalyzeRequest(request_id="cancelled-request"),
            _make_context(),
        )

    warning.assert_called_once()

    assert info.call_count == 2
    assert info.call_args_list[1].args[0] == "Analyze request cancelled"
    assert info.call_args_list[1].kwargs["extra"] == {
        "request_id": "cancelled-request",
    }

    assert request_id_var.get(_UNSET) is previous


@pytest.mark.asyncio
async def test_analyze_propagates_unexpected_exceptions(
    monkeypatch,
) -> None:
    info = Mock()
    warning = Mock(side_effect=RuntimeError("unexpected failure"))

    monkeypatch.setattr(servicer_module.logger, "info", info)
    monkeypatch.setattr(servicer_module.logger, "warning", warning)

    previous = request_id_var.get(_UNSET)

    with pytest.raises(
        RuntimeError,
        match="unexpected failure",
    ):
        await AnalysisEngineServicer().Analyze(
            analysis_pb2.AnalyzeRequest(request_id="request-456"),
            _make_context(),
        )

    assert request_id_var.get(_UNSET) is previous
