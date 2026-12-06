from __future__ import annotations

from typing import cast
from unittest.mock import MagicMock, patch

import grpc

from console.analysis.client import call_analysis_service
from console.config import ConnectionConfig
from resumeranker.analysis.v1 import analysis_pb2


def _config() -> ConnectionConfig:
    return ConnectionConfig(
        host="localhost",
        port=50051,
        timeout_seconds=30.0,
    )


def _response() -> analysis_pb2.AnalyzeResponse:
    return analysis_pb2.AnalyzeResponse(
        report=analysis_pb2.AnalysisReport(
            summary="Analysis completed.",
        ),
        request_id="request-123",
    )


@patch("console.analysis.client.analysis_pb2_grpc.AnalysisEngineServiceStub")
@patch("console.analysis.client.grpc.insecure_channel")
def test_call_analysis_service_success(
    mock_channel_factory: MagicMock,
    mock_stub_class: MagicMock,
) -> None:
    channel_context = MagicMock()
    channel = MagicMock()
    channel_context.__enter__.return_value = channel
    mock_channel_factory.return_value = channel_context

    response = _response()
    mock_stub_class.return_value.Analyze.return_value = response

    result, error, request_id, elapsed = call_analysis_service(
        _config(),
        b"job-description-pdf",
        b"resume-pdf",
    )

    assert result is response
    assert error is None
    assert request_id.startswith("ui-")
    assert elapsed >= 0

    mock_channel_factory.assert_called_once_with("localhost:50051")
    mock_stub_class.assert_called_once_with(channel)

    request = mock_stub_class.return_value.Analyze.call_args.args[0]

    assert request.request_id == request_id
    assert len(request.documents) == 2

    resume, job_description = request.documents

    assert resume.id == "resume"
    assert resume.role == "resume"
    assert resume.filename == "resume.pdf"
    assert resume.media_type == "application/pdf"
    assert resume.content == b"resume-pdf"

    assert job_description.id == "job-description"
    assert job_description.role == "job_description"
    assert job_description.filename == "job-description.pdf"
    assert job_description.media_type == "application/pdf"
    assert job_description.content == b"job-description-pdf"

    mock_stub_class.return_value.Analyze.assert_called_once_with(
        request,
        timeout=30.0,
    )


@patch("console.analysis.client.analysis_pb2_grpc.AnalysisEngineServiceStub")
@patch("console.analysis.client.grpc.insecure_channel")
def test_call_analysis_service_uses_custom_filenames(
    mock_channel_factory: MagicMock,
    mock_stub_class: MagicMock,
) -> None:
    channel_context = MagicMock()
    channel = MagicMock()
    channel_context.__enter__.return_value = channel
    mock_channel_factory.return_value = channel_context

    mock_stub_class.return_value.Analyze.return_value = _response()

    result, error, request_id, elapsed = call_analysis_service(
        _config(),
        b"jd",
        b"resume",
        jd_filename="role.pdf",
        resume_filename="candidate.pdf",
    )

    request = mock_stub_class.return_value.Analyze.call_args.args[0]

    assert request.documents[0].filename == "candidate.pdf"
    assert request.documents[1].filename == "role.pdf"
    assert result is not None
    assert error is None
    assert request_id.startswith("ui-")
    assert elapsed >= 0


class _FakeRpcError(grpc.RpcError):
    def code(self) -> grpc.StatusCode:
        return grpc.StatusCode.UNAVAILABLE

    def details(self) -> str:
        return "Connection refused."


@patch("console.analysis.client.analysis_pb2_grpc.AnalysisEngineServiceStub")
@patch("console.analysis.client.grpc.insecure_channel")
def test_call_analysis_service_grpc_error(
    mock_channel_factory: MagicMock,
    mock_stub_class: MagicMock,
) -> None:
    channel_context = MagicMock()
    channel = MagicMock()
    channel_context.__enter__.return_value = channel
    mock_channel_factory.return_value = channel_context

    mock_stub_class.return_value.Analyze.side_effect = _FakeRpcError()

    result, error, request_id, elapsed = call_analysis_service(
        _config(),
        b"jd",
        b"resume",
    )

    assert result is None
    assert error is not None
    assert "UNAVAILABLE" in error
    assert "Connection refused." in error
    assert request_id.startswith("ui-")
    assert elapsed >= 0


class _UnknownRpcError(grpc.RpcError):
    def code(self) -> grpc.StatusCode:
        return cast(grpc.StatusCode, None)

    def details(self) -> None:
        return None


@patch("console.analysis.client.analysis_pb2_grpc.AnalysisEngineServiceStub")
@patch("console.analysis.client.grpc.insecure_channel")
def test_call_analysis_service_unknown_grpc_error(
    mock_channel_factory: MagicMock,
    mock_stub_class: MagicMock,
) -> None:
    channel_context = MagicMock()
    channel = MagicMock()
    channel_context.__enter__.return_value = channel
    mock_channel_factory.return_value = channel_context

    mock_stub_class.return_value.Analyze.side_effect = _UnknownRpcError()

    result, error, request_id, elapsed = call_analysis_service(
        _config(),
        b"jd",
        b"resume",
    )

    assert result is None
    assert error is not None
    assert "[UNKNOWN]" in error
    assert "No additional details were provided." in error
    assert request_id.startswith("ui-")
    assert elapsed >= 0
