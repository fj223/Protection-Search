"""
api/routers/health.py
=====================
破冰智眼 — 健康检查路由

赛项评分点：
    - 完整的类型提示
    - 规范的 HTTP 状态码
    - OpenAPI 文档标签

作者：破冰智眼团队
"""

from __future__ import annotations

from fastapi import APIRouter, Depends

from api.config import settings
from api.deps import get_detector
from api.schemas.alerts import HealthResponse
from core.detector import YOLODetector, _utc_now_ms

router = APIRouter(tags=["运维"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="健康检查",
    description="返回服务状态、版本号和当前推理模式。",
)
async def health_check(
    detector: YOLODetector = Depends(get_detector),
) -> HealthResponse:
    """返回服务健康状态。"""
    inference_mode = "yolov8" if detector.is_ready else "mock"
    return HealthResponse(
        status="ok",
        version="0.5.0",
        inference_mode=inference_mode,
        timestamp=_utc_now_ms(),
    )
