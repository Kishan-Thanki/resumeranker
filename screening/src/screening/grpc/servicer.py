from __future__ import annotations

import asyncio
from uuid import uuid4

import grpc
from resumeranker.analysis.v1 import analysis_pb2, analysis_pb2_grpc
from screening.core.logger import logger, request_id_var


class AnalysisEngineServicer(analysis_pb2_grpc.AnalysisEngineServiceServicer):
    async def Analyze(
        self,
        request: analysis_pb2.AnalyzeRequest,
        context: grpc.aio.ServicerContext,
    ) -> analysis_pb2.AnalyzeResponse:
        request_id = request.request_id or uuid4().hex
        context_token = request_id_var.set(request_id)

        try:
            logger.info(
                "Received gRPC Analyze request",
                extra={"request_id": request_id},
            )

            logger.warning(
                "Analysis processing is not implemented yet",
                extra={"request_id": request_id},
            )

            return analysis_pb2.AnalyzeResponse(
                error=analysis_pb2.AnalysisError(
                    code="NOT_IMPLEMENTED",
                    message="Analysis processing is not implemented yet.",
                    retryable=False,
                ),
                request_id=request_id,
            )

        except asyncio.CancelledError:
            logger.info(
                "Analyze request cancelled",
                extra={"request_id": request_id},
            )
            raise

        finally:
            request_id_var.reset(context_token)
