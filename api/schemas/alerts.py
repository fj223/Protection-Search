"""
api/schemas/alerts.py
=====================
破冰智眼 — 缺陷预警与帧数据 Pydantic 模型

赛项评分点：
    - 严格的类型提示 + field_validator 数据校验
    - 所有字段均有 description（自动生成 OpenAPI 文档）

作者：破冰智眼团队
"""

from __future__ import annotations

from typing import List

from pydantic import BaseModel, Field, field_validator


class DefectAlert(BaseModel):
    """
    缺陷预警数据模型。

    每个检测目标生成一条记录，随帧数据一起推送到前端。
    """

    timestamp: str = Field(
        ..., description="ISO 8601 UTC 时间戳，精确到毫秒"
    )
    defect_type: str = Field(
        ..., description="缺陷类型：ice_coverage / crack / wear"
    )
    confidence: float = Field(
        ..., ge=0.0, le=1.0, description="模型置信度 [0, 1]"
    )
    bounding_box: List[float] = Field(
        ...,
        min_length=4,
        max_length=4,
        description="检测框坐标 [x1, y1, x2, y2]（像素）",
    )
    frame_index: int = Field(default=0, ge=0, description="帧编号（从 0 开始）")
    severity: str = Field(default="medium", description="预警等级：low / medium / high")

    @field_validator("bounding_box")
    @classmethod
    def validate_bbox(cls, v: List[float]) -> List[float]:
        if len(v) != 4:
            raise ValueError(f"bounding_box 必须包含 4 个元素，收到 {len(v)} 个")
        x1, y1, x2, y2 = v
        if x2 <= x1 or y2 <= y1:
            raise ValueError(
                f"坐标无效：x2({x2})>x1({x1}), y2({y2})>y1({y1}) 必须成立"
            )
        return [round(c, 2) for c in v]

    @field_validator("severity")
    @classmethod
    def validate_severity(cls, v: str) -> str:
        if v not in {"low", "medium", "high"}:
            raise ValueError(f"severity 必须为 low/medium/high，收到：{v}")
        return v


class DualModalPayload(BaseModel):
    """
    双模态 WebSocket 帧数据包。

    同时携带可见光（RGB）和伪红外（IR）两路图像及预警列表。
    """

    frame_index: int = Field(..., description="当前帧编号")
    fps: float = Field(..., description="实时 FPS")
    rgb_base64: str = Field(..., description="可见光 JPEG Base64（含检测框标注）")
    ir_base64: str = Field(..., description="伪红外热成像 JPEG Base64（含热斑增强）")
    alerts: List[DefectAlert] = Field(
        default_factory=list, description="本帧预警列表"
    )
    timestamp: str = Field(..., description="帧处理时间戳（UTC ISO 8601）")
    inference_mode: str = Field(
        default="yolov8", description="推理模式：yolov8 / mock"
    )


class StreamInitConfig(BaseModel):
    """
    WebSocket 视频流初始化配置（客户端首次发送）。"""

    video_path: str = Field(
        default="data/sample.mp4", description="视频文件路径"
    )
    fps_limit: float = Field(
        default=25.0, ge=1.0, le=120.0, description="最大推送帧率"
    )
    rgb_quality: int = Field(
        default=80, ge=10, le=100, description="RGB JPEG 质量"
    )
    ir_quality: int = Field(
        default=70, ge=10, le=100, description="IR JPEG 质量"
    )


class HealthResponse(BaseModel):
    """健康检查响应模型。"""

    status: str = Field(default="ok", description="服务状态")
    service: str = Field(
        default="train-defect-detection-system", description="服务名称"
    )
    version: str = Field(description="服务版本号")
    inference_mode: str = Field(description="当前推理模式")
    ir_generator: str = Field(default="enabled", description="IR 生成器状态")
    timestamp: str = Field(description="UTC ISO 8601 时间戳")


class DetectImageResponse(BaseModel):
    """单帧检测响应模型。"""

    status: str = Field(default="ok", description="请求状态")
    alerts: List[DefectAlert] = Field(
        default_factory=list, description="检测到的缺陷列表"
    )
    rgb_base64: str = Field(description="RGB 标注图 Base64")
    ir_base64: str = Field(description="IR 热成像图 Base64")
    alert_count: int = Field(description="缺陷总数")


class ErrorResponse(BaseModel):
    """统一错误响应模型。"""

    error: str = Field(description="错误码")
    message: str = Field(description="错误描述")
    detail: str | None = Field(default=None, description="详细错误信息（仅 debug 模式）")
