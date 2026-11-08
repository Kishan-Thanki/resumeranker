from __future__ import annotations

import asyncio
import signal
from collections.abc import Callable
from dataclasses import dataclass
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest
from grpc_health.v1 import health_pb2

from screening.grpc import server as server_module
from screening.grpc.config import GrpcServerConfig
from screening.grpc.servicer import AnalysisEngineServicer


class FakeSignalLoop:
    def __init__(self) -> None:
        self.handlers: dict[signal.Signals, Callable[[], None]] = {}
        self.added: list[signal.Signals] = []
        self.removed: list[signal.Signals] = []
        self.fail_on_add: signal.Signals | None = None

    def add_signal_handler(
        self,
        sig: signal.Signals,
        callback: Callable[[], None],
    ) -> None:
        self.added.append(sig)

        if sig == self.fail_on_add:
            raise OSError(f"Cannot register {sig.name}")

        self.handlers[sig] = callback

    def remove_signal_handler(self, sig: signal.Signals) -> bool:
        self.removed.append(sig)
        self.handlers.pop(sig, None)
        return True


class FakeServer:
    def __init__(
        self,
        *,
        bound_port: int = 50051,
        start_error: Exception | None = None,
        stop_error: Exception | None = None,
    ) -> None:
        self.bound_port = bound_port
        self.start_error = start_error
        self.stop_error = stop_error

        self.address: str | None = None
        self.start_calls = 0
        self.stop_calls: list[float] = []
        self.started = False
        self.stopped = False

        self.on_start: Callable[[], None] | None = None

    def add_insecure_port(self, address: str) -> int:
        self.address = address
        return self.bound_port

    async def start(self) -> None:
        self.start_calls += 1

        if self.start_error is not None:
            raise self.start_error

        self.started = True

        if self.on_start is not None:
            self.on_start()

    async def stop(self, *, grace: float) -> None:
        self.stop_calls.append(grace)

        if self.stop_error is not None:
            raise self.stop_error

        self.stopped = True


class FakeHealthServicer:
    def __init__(
        self,
        *,
        fail_on_set_call: int | None = None,
        shutdown_error: Exception | None = None,
    ) -> None:
        self.fail_on_set_call = fail_on_set_call
        self.shutdown_error = shutdown_error

        self.set_calls: list[tuple[str, int]] = []
        self.graceful_shutdown_calls = 0

    async def set(self, service: str, status: int) -> None:
        self.set_calls.append((service, status))

        if len(self.set_calls) == self.fail_on_set_call:
            raise RuntimeError("Health status update failed")

    async def enter_graceful_shutdown(self) -> None:
        self.graceful_shutdown_calls += 1

        if self.shutdown_error is not None:
            raise self.shutdown_error


@dataclass(slots=True)
class ServerFakes:
    loop: FakeSignalLoop
    grpc_config_loader: Mock
    llm_config_loader: Mock
    llm_client_factory: Mock
    workflow_factory: Mock
    server_factory: Mock
    health_factory: Mock
    register_analysis: Mock
    register_health: Mock
    construction: Mock
    grpc_config: GrpcServerConfig
    llm_config: object
    llm_client: object
    workflow: object


def install_server_fakes(
    monkeypatch: pytest.MonkeyPatch,
    fake_server: FakeServer,
    fake_health: FakeHealthServicer,
    *,
    config: GrpcServerConfig | None = None,
) -> ServerFakes:
    fake_loop = FakeSignalLoop()

    grpc_config = config or GrpcServerConfig()
    llm_config = object()
    llm_client = object()
    workflow = object()

    grpc_config_loader = Mock(return_value=grpc_config)
    llm_config_loader = Mock(return_value=llm_config)
    llm_client_factory = Mock(return_value=llm_client)
    workflow_factory = Mock(return_value=workflow)

    server_factory = Mock(return_value=fake_server)
    health_factory = Mock(return_value=fake_health)

    register_analysis = Mock()
    register_health = Mock()

    construction = Mock()
    construction.attach_mock(grpc_config_loader, "load_grpc_config")
    construction.attach_mock(llm_config_loader, "load_llm_config")
    construction.attach_mock(llm_client_factory, "LiteLLMClient")
    construction.attach_mock(workflow_factory, "ScreeningWorkflow")
    construction.attach_mock(server_factory, "grpc_server")

    running_loop = asyncio.get_running_loop()

    monkeypatch.setattr(
        running_loop,
        "add_signal_handler",
        fake_loop.add_signal_handler,
    )
    monkeypatch.setattr(
        running_loop,
        "remove_signal_handler",
        fake_loop.remove_signal_handler,
    )

    monkeypatch.setattr(
        server_module,
        "load_grpc_config",
        grpc_config_loader,
    )
    monkeypatch.setattr(
        server_module,
        "load_llm_config",
        llm_config_loader,
    )
    monkeypatch.setattr(
        server_module,
        "LiteLLMClient",
        llm_client_factory,
    )
    monkeypatch.setattr(
        server_module,
        "ScreeningWorkflow",
        workflow_factory,
    )
    monkeypatch.setattr(
        server_module.grpc.aio,
        "server",
        server_factory,
    )

    fake_health_module = SimpleNamespace(
        aio=SimpleNamespace(
            HealthServicer=health_factory,
        ),
    )

    monkeypatch.setattr(
        server_module,
        "health",
        fake_health_module,
    )
    monkeypatch.setattr(
        server_module.analysis_pb2_grpc,
        "add_AnalysisEngineServiceServicer_to_server",
        register_analysis,
    )
    monkeypatch.setattr(
        server_module.health_pb2_grpc,
        "add_HealthServicer_to_server",
        register_health,
    )

    return ServerFakes(
        loop=fake_loop,
        grpc_config_loader=grpc_config_loader,
        llm_config_loader=llm_config_loader,
        llm_client_factory=llm_client_factory,
        workflow_factory=workflow_factory,
        server_factory=server_factory,
        health_factory=health_factory,
        register_analysis=register_analysis,
        register_health=register_health,
        construction=construction,
        grpc_config=grpc_config,
        llm_config=llm_config,
        llm_client=llm_client,
        workflow=workflow,
    )


@pytest.mark.asyncio
async def test_serve_loads_dependencies_and_starts_server(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config = GrpcServerConfig(
        port=50052,
        shutdown_grace_seconds=15.0,
    )

    fake_server = FakeServer(bound_port=50052)
    fake_health = FakeHealthServicer()

    fakes = install_server_fakes(
        monkeypatch,
        fake_server,
        fake_health,
        config=config,
    )

    fake_server.on_start = lambda: fakes.loop.handlers[signal.SIGTERM]()

    await server_module.serve()

    expected_options = (
        (
            "grpc.max_receive_message_length",
            config.max_receive_message_bytes,
        ),
        (
            "grpc.max_send_message_length",
            config.max_send_message_bytes,
        ),
    )

    fakes.grpc_config_loader.assert_called_once_with()
    fakes.llm_config_loader.assert_called_once_with()

    fakes.llm_client_factory.assert_called_once_with(
        fakes.llm_config,
    )
    fakes.workflow_factory.assert_called_once_with(
        fakes.llm_client,
    )

    fakes.server_factory.assert_called_once_with(
        options=expected_options,
    )

    fakes.construction.assert_has_calls(
        [
            call.load_grpc_config(),
            call.load_llm_config(),
            call.LiteLLMClient(fakes.llm_config),
            call.ScreeningWorkflow(fakes.llm_client),
            call.grpc_server(options=expected_options),
        ],
    )

    fakes.health_factory.assert_called_once_with()

    assert fake_server.address == "[::]:50052"
    assert fake_server.started is True
    assert fake_server.stopped is True
    assert fake_server.start_calls == 1
    assert fake_server.stop_calls == [15.0]

    fakes.register_analysis.assert_called_once()

    registered_servicer, registered_server = fakes.register_analysis.call_args.args

    assert isinstance(registered_servicer, AnalysisEngineServicer)
    assert registered_servicer._workflow is fakes.workflow
    assert registered_server is fake_server

    fakes.register_health.assert_called_once_with(
        fake_health,
        fake_server,
    )

    service_name = server_module._ANALYSIS_SERVICE_NAME

    assert fake_health.set_calls == [
        ("", health_pb2.HealthCheckResponse.NOT_SERVING),
        (service_name, health_pb2.HealthCheckResponse.NOT_SERVING),
        ("", health_pb2.HealthCheckResponse.SERVING),
        (service_name, health_pb2.HealthCheckResponse.SERVING),
    ]

    assert fake_health.graceful_shutdown_calls == 1

    assert fakes.loop.added == [
        signal.SIGTERM,
        signal.SIGINT,
    ]

    assert fakes.loop.removed == [
        signal.SIGTERM,
        signal.SIGINT,
    ]


@pytest.mark.asyncio
async def test_serve_stops_when_grpc_configuration_loading_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_server = FakeServer()
    fake_health = FakeHealthServicer()

    fakes = install_server_fakes(
        monkeypatch,
        fake_server,
        fake_health,
    )

    fakes.grpc_config_loader.side_effect = ValueError(
        "Invalid gRPC configuration",
    )

    with pytest.raises(
        ValueError,
        match="Invalid gRPC configuration",
    ):
        await server_module.serve()

    fakes.grpc_config_loader.assert_called_once_with()
    fakes.llm_config_loader.assert_not_called()
    fakes.llm_client_factory.assert_not_called()
    fakes.workflow_factory.assert_not_called()
    fakes.server_factory.assert_not_called()


@pytest.mark.asyncio
async def test_serve_stops_when_llm_configuration_loading_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_server = FakeServer()
    fake_health = FakeHealthServicer()

    fakes = install_server_fakes(
        monkeypatch,
        fake_server,
        fake_health,
    )

    fakes.llm_config_loader.side_effect = ValueError(
        "LLM configuration is invalid",
    )

    with pytest.raises(
        ValueError,
        match="LLM configuration is invalid",
    ):
        await server_module.serve()

    fakes.grpc_config_loader.assert_called_once_with()
    fakes.llm_config_loader.assert_called_once_with()
    fakes.llm_client_factory.assert_not_called()
    fakes.workflow_factory.assert_not_called()
    fakes.server_factory.assert_not_called()


@pytest.mark.asyncio
async def test_serve_stops_when_llm_client_initialization_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_server = FakeServer()
    fake_health = FakeHealthServicer()

    fakes = install_server_fakes(
        monkeypatch,
        fake_server,
        fake_health,
    )

    fakes.llm_client_factory.side_effect = RuntimeError(
        "LLM client initialization failed",
    )

    with pytest.raises(
        RuntimeError,
        match="LLM client initialization failed",
    ):
        await server_module.serve()

    fakes.llm_client_factory.assert_called_once_with(
        fakes.llm_config,
    )
    fakes.workflow_factory.assert_not_called()
    fakes.server_factory.assert_not_called()


@pytest.mark.asyncio
async def test_serve_stops_when_workflow_initialization_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_server = FakeServer()
    fake_health = FakeHealthServicer()

    fakes = install_server_fakes(
        monkeypatch,
        fake_server,
        fake_health,
    )

    fakes.workflow_factory.side_effect = RuntimeError(
        "Workflow initialization failed",
    )

    with pytest.raises(
        RuntimeError,
        match="Workflow initialization failed",
    ):
        await server_module.serve()

    fakes.llm_client_factory.assert_called_once_with(
        fakes.llm_config,
    )
    fakes.workflow_factory.assert_called_once_with(
        fakes.llm_client,
    )
    fakes.server_factory.assert_not_called()


@pytest.mark.asyncio
async def test_serve_fails_when_port_binding_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_server = FakeServer(bound_port=0)
    fake_health = FakeHealthServicer()

    fakes = install_server_fakes(
        monkeypatch,
        fake_server,
        fake_health,
    )

    with pytest.raises(
        RuntimeError,
        match="Failed to bind gRPC server",
    ):
        await server_module.serve()

    fake_server_started = fake_server.start_calls == 0

    assert fake_server_started
    assert fakes.loop.added == []
    assert fake_health.graceful_shutdown_calls == 0


@pytest.mark.asyncio
async def test_serve_cleans_up_partial_signal_registration(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_server = FakeServer()
    fake_health = FakeHealthServicer()

    fakes = install_server_fakes(
        monkeypatch,
        fake_server,
        fake_health,
    )

    fakes.loop.fail_on_add = signal.SIGINT

    with pytest.raises(
        OSError,
        match="Cannot register SIGINT",
    ):
        await server_module.serve()

    assert fakes.loop.added == [
        signal.SIGTERM,
        signal.SIGINT,
    ]

    assert fakes.loop.removed == [
        signal.SIGTERM,
    ]

    assert fake_server.start_calls == 0
    assert fake_server.stop_calls == []


@pytest.mark.asyncio
async def test_serve_propagates_server_start_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_server = FakeServer(
        start_error=RuntimeError("Server startup failed"),
    )
    fake_health = FakeHealthServicer()

    fakes = install_server_fakes(
        monkeypatch,
        fake_server,
        fake_health,
    )

    with pytest.raises(
        RuntimeError,
        match="Server startup failed",
    ):
        await server_module.serve()

    assert fake_server.start_calls == 1
    assert fake_server.started is False
    assert fake_server.stop_calls == []
    assert fake_health.graceful_shutdown_calls == 0

    assert fakes.loop.removed == [
        signal.SIGTERM,
        signal.SIGINT,
    ]


@pytest.mark.asyncio
async def test_serve_stops_server_if_serving_health_update_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_server = FakeServer()
    fake_health = FakeHealthServicer(fail_on_set_call=3)

    fakes = install_server_fakes(
        monkeypatch,
        fake_server,
        fake_health,
    )

    with pytest.raises(
        RuntimeError,
        match="Health status update failed",
    ):
        await server_module.serve()

    assert fake_server.started is True
    assert fake_server.stop_calls == [30.0]
    assert fake_server.stopped is True
    assert fake_health.graceful_shutdown_calls == 1

    assert fakes.loop.removed == [
        signal.SIGTERM,
        signal.SIGINT,
    ]


@pytest.mark.asyncio
async def test_serve_handles_task_cancellation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_server = FakeServer()
    fake_health = FakeHealthServicer()

    fakes = install_server_fakes(
        monkeypatch,
        fake_server,
        fake_health,
    )

    started = asyncio.Event()
    fake_server.on_start = started.set

    task = asyncio.create_task(server_module.serve())

    await asyncio.wait_for(
        started.wait(),
        timeout=2.0,
    )

    task.cancel()

    with pytest.raises(asyncio.CancelledError):
        await task

    assert fake_server.started is True
    assert fake_server.stopped is True
    assert fake_server.stop_calls == [30.0]
    assert fake_health.graceful_shutdown_calls == 1

    assert fakes.loop.removed == [
        signal.SIGTERM,
        signal.SIGINT,
    ]


@pytest.mark.asyncio
async def test_serve_stops_server_when_health_shutdown_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_server = FakeServer()
    fake_health = FakeHealthServicer(
        shutdown_error=RuntimeError("Health shutdown failed"),
    )

    fakes = install_server_fakes(
        monkeypatch,
        fake_server,
        fake_health,
    )

    fake_server.on_start = lambda: fakes.loop.handlers[signal.SIGTERM]()

    with pytest.raises(
        RuntimeError,
        match="Health shutdown failed",
    ):
        await server_module.serve()

    assert fake_health.graceful_shutdown_calls == 1
    assert fake_server.stop_calls == [30.0]
    assert fake_server.stopped is True

    assert fakes.loop.removed == [
        signal.SIGTERM,
        signal.SIGINT,
    ]


@pytest.mark.asyncio
async def test_serve_propagates_server_stop_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_server = FakeServer(
        stop_error=RuntimeError("Server shutdown failed"),
    )
    fake_health = FakeHealthServicer()

    fakes = install_server_fakes(
        monkeypatch,
        fake_server,
        fake_health,
    )

    fake_server.on_start = lambda: fakes.loop.handlers[signal.SIGTERM]()

    with pytest.raises(
        RuntimeError,
        match="Server shutdown failed",
    ):
        await server_module.serve()

    assert fake_health.graceful_shutdown_calls == 1
    assert fake_server.stop_calls == [30.0]
    assert fake_server.stopped is False

    assert fakes.loop.removed == [
        signal.SIGTERM,
        signal.SIGINT,
    ]
