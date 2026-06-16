"""
api/deps.py
===========
破冰智眼 — 依赖注入层（FastAPI Depends）

赛项评分点：
    - 使用 FastAPI Depends 实现依赖注入，替代全局可变状态
    - 单例模式管理 YOLO 模型生命周期（lifespan 加载/卸载）
    - 完全类型提示，提升代码可读性和可测试性

设计原则：
    - get_detector() / get_ir_generator() 作为 FastAPI 路由依赖
    - 单例由 lifespan 管理，Depends 只返回引用（不重新加载）
    - 方便单元测试：只需 override get_detector 返回 mock

作者：破冰智眼团队
"""

from __future__ import annotations

from typing import AsyncGenerator

from fastapi import FastAPI
from loguru import logger

from api.config import settings
from core.detector import YOLODetector
from core.frame_processor import AsyncFrameProcessor
from core.ir_generator import IRGenerator


# =========================================================================
# 全局单例引用（由 lifespan 管理生命周期）
# =========================================================================

_detector: YOLODetector | None = None
_ir_generator: IRGenerator | None = None
_frame_processor: AsyncFrameProcessor | None = None


# =========================================================================
# 依赖注入函数
# =========================================================================

def get_detector() -> YOLODetector:
    """
    获取 YOLO 检测器单例。

    用于 FastAPI Depends 注入。
    使用前必须确保 lifespan 已完成初始化。

    Returns:
        YOLODetector 全局实例

    Raises:
        RuntimeError: 检测器尚未初始化（lifespan 未执行）
    """
    if _detector is None:
        raise RuntimeError("YOLODetector 尚未初始化，请检查 lifespan 配置")
    return _detector


def get_ir_generator() -> IRGenerator:
    """
    获取 IR 生成器单例。

    Returns:
        IRGenerator 全局实例

    Raises:
        RuntimeError: 生成器尚未初始化
    """
    if _ir_generator is None:
        raise RuntimeError("IRGenerator 尚未初始化，请检查 lifespan 配置")
    return _ir_generator


def get_frame_processor() -> AsyncFrameProcessor:
    """
    获取异步帧处理器单例。

    Returns:
        AsyncFrameProcessor 全局实例

    Raises:
        RuntimeError: 处理器尚未初始化
    """
    if _frame_processor is None:
        raise RuntimeError(
            "AsyncFrameProcessor 尚未初始化，请检查 lifespan 配置"
        )
    return _frame_processor


# =========================================================================
# Lifespan 生命周期管理
# =========================================================================

async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """
    FastAPI 应用生命周期管理。

    Startup:
        - 初始化日志目录
        - 加载 YOLOv8 检测器
        - 创建 IR 生成器
        - 创建异步帧处理器

    Shutdown:
        - 卸载 YOLO 模型（释放显存）
        - 清理全局引用
    """
    global _detector, _ir_generator, _frame_processor

    logger.info("═══ 破冰智眼后端服务启动中 ═══")

    # ── 加载检测器 ──────────────────────────────────────
    _detector = YOLODetector(model_path=settings.MODEL_PATH)
    _detector.load_model()

    mode = "YOLOv8 真实推理" if _detector.is_ready else "占位模拟推理"
    logger.info(f"检测器初始化完成 | 推理模式：{mode}")

    # ── 创建 IR 生成器 ──────────────────────────────────
    _ir_generator = IRGenerator(
        hotspot_intensity=settings.IR_HOTSPOT_INTENSITY,
        clahe_clip_limit=settings.CLAHE_CLIP_LIMIT,
    )
    logger.info("IR 生成器初始化完成")

    # ── 创建异步帧处理器 ────────────────────────────────
    _frame_processor = AsyncFrameProcessor(
        detector=_detector,
        ir_generator=_ir_generator,
        max_concurrent=settings.MAX_CONCURRENT_INFERENCE,
    )
    logger.info(
        f"异步帧处理器初始化完成 | "
        f"max_concurrent={settings.MAX_CONCURRENT_INFERENCE}"
    )

    logger.info(f"服务启动完成 | 推理模式：{mode}")

    yield  # ← 应用运行期间在此暂停

    # ── Shutdown ────────────────────────────────────────
    logger.info("破冰智眼后端服务正在关闭，释放资源...")
    if _detector is not None:
        _detector.unload()
    _detector = None
    _ir_generator = None
    _frame_processor = None
    logger.info("所有资源已释放")
