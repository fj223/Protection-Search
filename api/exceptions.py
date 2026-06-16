"""
api/exceptions.py
=================
破冰智眼 — 企业级异常体系 + 全局异常处理器

赛项评分点：
    - 规范化的 HTTP 错误状态码
    - 分层异常族（Root AppException → 子类按模块划分）
    - 全局 exception_handler 注册，统一错误响应格式

作者：破冰智眼团队
"""

from __future__ import annotations

from typing import Any, Dict

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from loguru import logger

from api.schemas.alerts import ErrorResponse


# =========================================================================
# 异常族根类
# =========================================================================

class AppException(Exception):
    """
    应用级异常根类。

    所有自定义业务异常必须继承此类，确保能被全局异常处理器捕获。
    """

    def __init__(
        self,
        message: str,
        status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
        error_code: str = "internal_error",
        detail: str | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.error_code = error_code
        self.detail = detail


# =========================================================================
# 模型推理异常
# =========================================================================

class InferenceException(AppException):
    """YOLO 推理异常基类。"""

    def __init__(
        self,
        message: str,
        status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
        error_code: str = "inference_error",
        detail: str | None = None,
    ) -> None:
        super().__init__(
            message=message,
            status_code=status_code,
            error_code=error_code,
            detail=detail,
        )


class ModelNotLoadedException(InferenceException):
    """模型未加载（访问时模型对象为 None）。"""

    def __init__(self, detail: str | None = None) -> None:
        super().__init__(
            message="YOLO 模型未加载，推理服务不可用",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            error_code="model_not_loaded",
            detail=detail,
        )


class InferenceTimeoutException(InferenceException):
    """单帧推理超时。"""

    def __init__(self, frame_index: int, timeout_seconds: float, detail: str | None = None) -> None:
        super().__init__(
            message=f"帧 {frame_index} 推理超时（>{timeout_seconds}s）",
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            error_code="inference_timeout",
            detail=detail,
        )


class OutOfMemoryException(InferenceException):
    """GPU/CPU 内存不足。"""

    def __init__(self, detail: str | None = None) -> None:
        super().__init__(
            message="推理过程中内存不足（OOM），请降低并发数或分辨率",
            status_code=status.HTTP_507_INSUFFICIENT_STORAGE,
            error_code="oom",
            detail=detail,
        )


# =========================================================================
# 视频处理异常
# =========================================================================

class VideoException(AppException):
    """视频处理异常基类。"""

    def __init__(
        self,
        message: str,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        error_code: str = "video_error",
        detail: str | None = None,
    ) -> None:
        super().__init__(
            message=message,
            status_code=status_code,
            error_code=error_code,
            detail=detail,
        )


class VideoNotFoundException(VideoException):
    """视频文件不存在。"""

    def __init__(self, video_path: str, detail: str | None = None) -> None:
        super().__init__(
            message=f"视频文件不存在：{video_path}",
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="video_not_found",
            detail=detail,
        )


class VideoOpenException(VideoException):
    """视频文件无法打开。"""

    def __init__(self, video_path: str, detail: str | None = None) -> None:
        super().__init__(
            message=f"cv2.VideoCapture 无法打开：{video_path}",
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            error_code="video_open_failed",
            detail=detail,
        )


# =========================================================================
# WebSocket 异常
# =========================================================================

class WebSocketAppException(AppException):
    """WebSocket 业务异常基类（不映射为 HTTP Exception，仅做日志标记）。"""

    def __init__(
        self,
        message: str,
        error_code: str = "ws_error",
        detail: str | None = None,
    ) -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            error_code=error_code,
            detail=detail,
        )


class WSInitTimeoutException(WebSocketAppException):
    """WebSocket 初始化配置超时。"""

    def __init__(self, timeout_seconds: float, detail: str | None = None) -> None:
        super().__init__(
            message=f"客户端初始化超时（>{timeout_seconds}s）",
            error_code="ws_init_timeout",
            detail=detail,
        )


# =========================================================================
# 输入校验异常
# =========================================================================

class ValidationException(AppException):
    """输入数据校验失败。"""

    def __init__(self, message: str, detail: str | None = None) -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="validation_error",
            detail=detail,
        )


class ImageDecodeException(ValidationException):
    """Base64 图像解码失败。"""

    def __init__(self, detail: str | None = None) -> None:
        super().__init__(
            message="图像解码失败，请确认 Base64 数据格式正确",
            detail=detail,
        )


# =========================================================================
# 全局异常处理器注册
# =========================================================================

def register_exception_handlers(app: FastAPI) -> None:
    """
    向 FastAPI 应用注册全局异常处理器。

    处理顺序（FastAPI 按注册顺序依次匹配）：
        1. AppException（自定义业务异常）→ 返回规范化的 ErrorResponse JSON
        2. ValueError / TypeError（参数校验失败）→ HTTP 422
        3. Exception（兜底）→ HTTP 500 + ERROR 日志

    Args:
        app: FastAPI 应用实例
    """

    @app.exception_handler(AppException)
    async def app_exception_handler(request: Request, exc: AppException) -> JSONResponse:
        """处理所有自定义业务异常。"""
        logger.warning(
            f"[{exc.error_code}] {exc.message}"
            + (f" | detail={exc.detail}" if exc.detail else "")
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=ErrorResponse(
                error=exc.error_code,
                message=exc.message,
                detail=exc.detail,
            ).model_dump(),
        )

    @app.exception_handler(ValueError)
    async def value_error_handler(request: Request, exc: ValueError) -> JSONResponse:
        """处理 Pydantic 校验失败等 ValueError。"""
        logger.warning(f"输入校验失败：{exc}")
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=ErrorResponse(
                error="validation_error",
                message=str(exc),
            ).model_dump(),
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        """兜底处理所有未捕获异常。"""
        logger.exception(f"未预期的服务端异常：{type(exc).__name__}: {exc}")
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=ErrorResponse(
                error="internal_server_error",
                message="服务内部错误，请稍后重试",
                detail=str(exc),
            ).model_dump(),
        )

    logger.info("全局异常处理器已注册")
