from __future__ import annotations

import asyncio
import logging
import signal

from grpc_health.v1 import health, health_pb2, health_pb2_grpc

import grpc
from resumeranker.analysis.v1 import analysis_pb2, analysis_pb2_grpc
from screening.grpc.config import load as load_grpc_config
from screening.grpc.servicer import AnalysisEngineServicer
from screening.llm.client import LiteLLMClient
from screening.llm.config import load as load_llm_config
from screening.workflow import ScreeningWorkflow

logger = logging.getLogger(__name__)

_ANALYSIS_SERVICE_NAME = analysis_pb2.DESCRIPTOR.services_by_name[
    "AnalysisEngineService"
].full_name


async def serve() -> None:
    grpc_config = load_grpc_config()
    llm_config = load_llm_config()

    llm_client = LiteLLMClient(llm_config)
    workflow = ScreeningWorkflow(llm_client)
    servicer = AnalysisEngineServicer(workflow)

    server = grpc.aio.server(
        options=(
            (
                "grpc.max_receive_message_length",
                grpc_config.max_receive_message_bytes,
            ),
            (
                "grpc.max_send_message_length",
                grpc_config.max_send_message_bytes,
            ),
        ),
    )

    analysis_pb2_grpc.add_AnalysisEngineServiceServicer_to_server(
        servicer,
        server,
    )

    health_servicer = health.aio.HealthServicer()  # pyright: ignore[reportAttributeAccessIssue]

    health_pb2_grpc.add_HealthServicer_to_server(
        health_servicer,
        server,
    )

    await health_servicer.set(
        "",
        health_pb2.HealthCheckResponse.NOT_SERVING,
    )
    await health_servicer.set(
        _ANALYSIS_SERVICE_NAME,
        health_pb2.HealthCheckResponse.NOT_SERVING,
    )

    bound_port = server.add_insecure_port(f"[::]:{grpc_config.port}")

    if bound_port == 0:
        raise RuntimeError(f"Failed to bind gRPC server to port {grpc_config.port}.")

    stop_event = asyncio.Event()
    loop = asyncio.get_running_loop()

    registered_signals: list[signal.Signals] = []
    server_started = False

    try:
        for sig in (signal.SIGTERM, signal.SIGINT):
            loop.add_signal_handler(sig, stop_event.set)
            registered_signals.append(sig)

        await server.start()
        server_started = True

        await health_servicer.set(
            "",
            health_pb2.HealthCheckResponse.SERVING,
        )
        await health_servicer.set(
            _ANALYSIS_SERVICE_NAME,
            health_pb2.HealthCheckResponse.SERVING,
        )

        logger.info(
            "gRPC server started",
            extra={"port": bound_port},
        )

        await stop_event.wait()

    except asyncio.CancelledError:
        logger.info("gRPC server task cancelled")
        raise

    finally:
        try:
            if server_started:
                logger.info("Stopping gRPC server...")

                try:
                    await health_servicer.enter_graceful_shutdown()
                finally:
                    await server.stop(
                        grace=grpc_config.shutdown_grace_seconds,
                    )

                logger.info("gRPC server stopped")

        finally:
            for sig in registered_signals:
                loop.remove_signal_handler(sig)
