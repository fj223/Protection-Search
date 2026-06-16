"""
api/routers/detect.py
=====================
破冰智眼 — 单帧双模态检测路由

赛项评分点：
    - 依赖注入：detector 和 ir_generator 通过 Depends 注入
    - 分层异常：使用自定义 AppException 替代裸 500
    - 类型提示全覆盖

作者：破冰智眼团队
"""

from __future__ import annotations

import base64

import cv2
import numpy as np
from fastapi import APIRouter, Depends, status
from loguru import logger

from api.deps import get_detector, get_ir_generator
from api.exceptions import ImageDecodeException, InferenceException
from api.schemas.alerts import DetectImageResponse
from core.detector import YOLODetector, _frame_to_base64
from core.ir_generator import IRGenerator

router = APIRouter(tags=["检测"])


@router.post(
    "/detect/image",
    response_model=DetectImageResponse,
    summary="单帧双模态检测",
    description=(
        "接收 Base64 编码图片，返回 RGB 标注图 + IR 热成像图 + 预警列表。\n\n"
        "适用于前端上传单张图片进行离线检测的场景。"
    ),
)
async def detect_image(
    image_base64: str,
    detector: YOLODetector = Depends(get_detector),
    ir_gen: IRGenerator = Depends(get_ir_generator),
) -> DetectImageResponse:
    """
    对单张 Base64 编码图片执行双模态检测。

    Args:
        image_base64: Base64 编码的 JPEG/PNG 图片数据

    Returns:
        DetectImageResponse: 包含 RGB 标注图、IR 热成像图、预警列表

    Raises:
        ImageDecodeException: 图像解码失败
        InferenceException: 推理过程异常
    """
    # ── 步骤 1：Base64 解码 ──────────────────────────
    try:
        img_bytes = base64.b64decode(image_base64)
        img_arr = np.frombuffer(img_bytes, dtype=np.uint8)
        frame = cv2.imdecode(img_arr, cv2.IMREAD_COLOR)
    except Exception as exc:
        logger.warning(f"Base64 解码失败：{exc}")
        raise ImageDecodeException(detail=str(exc))

    if frame is None:
        raise ImageDecodeException(
            detail="cv2.imdecode 返回 None，请确认 Base64 数据格式正确"
        )

    # ── 步骤 2：RGB 推理 ─────────────────────────────
    try:
        rgb_annotated, alerts = detector.infer(frame, frame_index=0)
    except Exception as exc:
        logger.error(f"单帧推理失败：{type(exc).__name__}: {exc}")
        raise InferenceException(
            message=f"推理服务内部错误：{exc}",
            error_code="inference_failed",
            detail=str(exc),
        )

    # ── 步骤 3：IR 热成像生成 ─────────────────────────
    try:
        ir_frame = ir_gen.generate(frame, alerts)
    except Exception as exc:
        logger.error(f"单帧 IR 生成失败：{type(exc).__name__}: {exc}")
        # 降级：使用快速 IR（无热斑增强）
        ir_frame = ir_gen.generate_fast(frame)

    # ── 步骤 4：Base64 编码返回 ───────────────────────
    try:
        rgb_b64 = _frame_to_base64(rgb_annotated, quality=80)
        ir_b64 = _frame_to_base64(ir_frame, quality=70)
    except Exception as exc:
        raise InferenceException(
            message=f"图像编码失败：{exc}",
            error_code="encode_failed",
            detail=str(exc),
        )

    return DetectImageResponse(
        alerts=alerts,
        rgb_base64=rgb_b64,
        ir_base64=ir_b64,
        alert_count=len(alerts),
    )
