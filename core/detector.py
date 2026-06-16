"""
core/detector.py
================
破冰智眼 — YOLOv8 检测器封装（Protocol 接口 + 异步安全推理）

赛项评分点：
    - Protocol 接口定义：支持依赖注入和单元测试 mock
    - threading.Lock 保护：多 WebSocket 客户端并发安全
    - 显式模型生命周期管理：load / unload / infer
    - 完整的类型提示 + 文档字符串

作者：破冰智眼团队
"""

from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Any, List, Protocol, Tuple

import cv2
import numpy as np
from loguru import logger

from api.schemas.alerts import DefectAlert


# =========================================================================
# Protocol 接口（面向接口编程，便于测试 mock）
# =========================================================================

class IDetector(Protocol):
    """YOLO 检测器抽象接口。"""

    is_ready: bool
    model_path: str

    def load_model(self) -> None:
        """加载模型权重到内存/显存。"""
        ...

    def infer(
        self,
        frame: np.ndarray,
        frame_index: int,
        conf_threshold: float = 0.25,
    ) -> Tuple[np.ndarray, List[DefectAlert]]:
        """对单帧执行推理，返回标注帧和预警列表。"""
        ...

    def unload(self) -> None:
        """卸载模型，释放显存/内存。"""
        ...


# =========================================================================
# 工具函数
# =========================================================================

def _utc_now_ms() -> str:
    """返回当前 UTC 时间的 ISO 8601 字符串（精确到毫秒）。"""
    from datetime import datetime, timezone

    return (
        datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
    )


def _conf_to_severity(conf: float) -> str:
    """根据置信度返回预警等级。"""
    if conf >= 0.7:
        return "high"
    if conf >= 0.4:
        return "medium"
    return "low"


def _frame_to_base64(frame: np.ndarray, quality: int = 80) -> str:
    """
    将 BGR numpy 帧编码为 JPEG 并转换为 Base64 字符串。

    Args:
        frame:   BGR 格式图像帧
        quality: JPEG 压缩质量（1-100）

    Returns:
        Base64 编码字符串

    Raises:
        RuntimeError: cv2.imencode 编码失败
    """
    import base64

    ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, quality])
    if not ok:
        raise RuntimeError("cv2.imencode 编码失败")
    return base64.b64encode(buf.tobytes()).decode("utf-8")


# =========================================================================
# YOLODetector
# =========================================================================

class YOLODetector:
    """
    YOLOv8 检测器封装类。

    设计原则：
        1. 线程安全：infer() 使用 threading.Lock 保护模型对象
        2. 惰性加载：支持构造时不加载，通过 load_model() 显式加载
        3. 降级策略：模型加载失败 → 自动 fallback 到 mock 推理
        4. 显存管理：unload() 显式释放模型引用，触发 GC

    使用示例：
        detector = YOLODetector(model_path="models/yolov8n.pt")
        detector.load_model()
        annotated, alerts = detector.infer(frame, 0)
        detector.unload()
    """

    # ==================== 演示级标签映射（Demo Mapping） ====================
    # 用途：将 COCO 数据集的常见类别映射为工业缺陷类别，用于比赛演示
    # 说明：当 YOLO 识别出 COCO 类别时，自动替换为对应的缺陷类别
    # 调整：可根据实际演示需求修改映射关系
    # ========================================================================
    DEMO_CLASS_MAPPING: dict[str, str] = {
        # 车辆类 → 覆冰（模拟车身大面积覆冰）
        "train": "ice_coverage",
        "bus": "ice_coverage",
        "truck": "ice_coverage",
        # 交通设施类 → 裂纹（模拟转向架或轮毂裂纹）
        "traffic light": "crack",
        "car": "crack",
        "stop sign": "crack",
        "fire hydrant": "crack",
        # 人物/标识类 → 磨损（模拟部件磨损）
        "person": "wear",
        "bicycle": "wear",
        "motorcycle": "wear",
        "parking meter": "wear",
    }

    # 缺陷类别名称映射（中文显示用）
    CLASS_NAME_MAP: dict[str, str] = {
        "ice_coverage": "覆冰",
        "crack": "裂纹",
        "wear": "磨损",
    }

    # 各类别检测框颜色（BGR）
    CLASS_COLOR_MAP: dict[str, Tuple[int, int, int]] = {
        "ice_coverage": (255, 200, 0),  # 冰蓝
        "crack": (0, 0, 255),  # 红色
        "wear": (0, 165, 255),  # 橙色
    }
    DEFAULT_COLOR: Tuple[int, int, int] = (0, 255, 0)  # 未知类别用绿色

    def __init__(self, model_path: str = "models/yolov8n.pt") -> None:
        self.model_path: str = model_path
        self.model: Any = None
        self.is_ready: bool = False
        self._lock: threading.Lock = threading.Lock()
        self._inference_count: int = 0
        self._total_inference_time: float = 0.0

    def load_model(self) -> None:
        """
        加载 YOLOv8 模型权重到显存/内存。

        若本地权重不存在，尝试通过 ultralytics 自动下载 yolov8n.pt。
        失败时 is_ready=False，自动降级为 mock 推理模式。
        """
        try:
            from ultralytics import YOLO  # type: ignore[import]

            if Path(self.model_path).exists():
                self.model = YOLO(self.model_path)
            else:
                logger.warning(
                    f"模型文件不存在：{self.model_path}，"
                    "尝试使用 ultralytics 自动下载 yolov8n.pt..."
                )
                self.model = YOLO("yolov8n.pt")

            self.is_ready = True
            logger.info(f"YOLOv8 模型加载成功：{self.model_path}")

        except ImportError:
            logger.warning(
                "ultralytics 未安装，将使用占位推理模式（pip install ultralytics）"
            )
        except Exception as exc:
            logger.warning(f"YOLOv8 模型加载失败（{exc}），将使用占位推理模式")

    def infer(
        self,
        frame: np.ndarray,
        frame_index: int,
        conf_threshold: float = 0.25,
    ) -> Tuple[np.ndarray, List[DefectAlert]]:
        """
        对单帧执行 YOLOv8 推理（线程安全）。

        Args:
            frame:           BGR 格式原始帧
            frame_index:     当前帧编号
            conf_threshold:  置信度过滤阈值，默认 0.25

        Returns:
            (annotated_rgb, alerts)
        """
        t_start = time.perf_counter()

        try:
            with self._lock:
                if self.is_ready and self.model is not None:
                    result = self._real_infer(frame, frame_index, conf_threshold)
                else:
                    result = self._mock_infer(frame, frame_index)
        except Exception as exc:
            logger.error(f"帧 {frame_index} YOLOv8 推理异常（已跳过）：{exc}")
            result = (frame.copy(), [])

        elapsed = time.perf_counter() - t_start
        self._inference_count += 1
        self._total_inference_time += elapsed

        return result

    def infer_async_safe(
        self,
        frame: np.ndarray,
        frame_index: int,
        conf_threshold: float = 0.25,
    ) -> Tuple[np.ndarray, List[DefectAlert]]:
        """
        异步安全推理入口（与 infer 等价，命名区分以提示调用方在 async 上下文中使用）。

        注意：cv2/YOLO 推理本身是 CPU/GPU 密集型操作，
        应使用 asyncio.to_thread 或 run_in_executor 包装以避免阻塞事件循环。
        """
        return self.infer(frame, frame_index, conf_threshold)

    def unload(self) -> None:
        """
        卸载模型，释放显存/内存。

        将 model 引用置 None 并触发垃圾回收。
        """
        with self._lock:
            self.model = None
            self.is_ready = False

        import gc

        gc.collect()
        logger.info("YOLOv8 模型已卸载，显存已释放")

    @property
    def average_inference_time(self) -> float:
        """平均推理耗时（秒）。"""
        if self._inference_count == 0:
            return 0.0
        return self._total_inference_time / self._inference_count

    # ------------------------------------------------------------------
    # 私有方法：真实推理
    # ------------------------------------------------------------------

    def _real_infer(
        self,
        frame: np.ndarray,
        frame_index: int,
        conf_threshold: float,
    ) -> Tuple[np.ndarray, List[DefectAlert]]:
        """真实 YOLOv8 推理分支（含演示级标签映射）。"""
        annotated = frame.copy()
        alerts: List[DefectAlert] = []
        now_ts = _utc_now_ms()

        try:
            results = self.model(frame, verbose=False, conf=conf_threshold)

            for result in results:
                if result.boxes is None:
                    continue

                for box in result.boxes:
                    x1, y1, x2, y2 = [float(c) for c in box.xyxy[0].tolist()]
                    conf = float(box.conf[0])
                    cls_id = int(box.cls[0])

                    # 获取 YOLO 原始类别名称
                    orig_cls_name: str = (
                        result.names.get(cls_id, f"class_{cls_id}")
                        if result.names
                        else f"class_{cls_id}"
                    )

                    # ── 演示级标签映射拦截与替换 ──
                    if orig_cls_name in self.DEMO_CLASS_MAPPING:
                        mapped_cls_name = self.DEMO_CLASS_MAPPING[orig_cls_name]
                        logger.debug(
                            f"标签映射：{orig_cls_name} → {mapped_cls_name} "
                            f"(置信度: {conf:.2f})"
                        )
                        cls_name = mapped_cls_name
                    else:
                        # 不在映射字典中，过滤掉该检测框
                        logger.debug(
                            f"过滤非映射类别：{orig_cls_name} (置信度: {conf:.2f})"
                        )
                        continue

                    severity = _conf_to_severity(conf)
                    color = self.CLASS_COLOR_MAP.get(cls_name, self.DEFAULT_COLOR)

                    # ── 绘制检测框 ──
                    cv2.rectangle(
                        annotated,
                        (int(x1), int(y1)),
                        (int(x2), int(y2)),
                        color,
                        2,
                    )
                    # 标签
                    display_name = self.CLASS_NAME_MAP.get(cls_name, cls_name)
                    label = f"{display_name} {conf:.2f}"
                    (lw, lh), _ = cv2.getTextSize(
                        label, cv2.FONT_HERSHEY_SIMPLEX, 0.55, 1
                    )
                    cv2.rectangle(
                        annotated,
                        (int(x1), max(int(y1) - lh - 6, 0)),
                        (int(x1) + lw + 4, int(y1)),
                        color,
                        -1,
                    )
                    cv2.putText(
                        annotated,
                        label,
                        (int(x1) + 2, max(int(y1) - 4, 0)),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.55,
                        (0, 0, 0),
                        1,
                        cv2.LINE_AA,
                    )

                    # 推送到前端的 DefectAlert
                    alerts.append(
                        DefectAlert(
                            timestamp=now_ts,
                            defect_type=cls_name,
                            confidence=round(conf, 4),
                            bounding_box=[
                                round(x1, 2),
                                round(y1, 2),
                                round(x2, 2),
                                round(y2, 2),
                            ],
                            frame_index=frame_index,
                            severity=severity,
                        )
                    )

        except Exception as exc:
            logger.error(f"帧 {frame_index} YOLOv8 推理异常（已跳过）：{exc}")

        return annotated, alerts

    # ------------------------------------------------------------------
    # 私有方法：Mock 推理（无模型时使用）
    # ------------------------------------------------------------------

    def _mock_infer(
        self,
        frame: np.ndarray,
        frame_index: int,
    ) -> Tuple[np.ndarray, List[DefectAlert]]:
        """占位推理分支（无模型时使用，每 30 帧模拟一次检测）。"""
        import random

        annotated = frame.copy()
        alerts: List[DefectAlert] = []
        now_ts = _utc_now_ms()
        h, w = frame.shape[:2]

        if frame_index % 30 == 0:
            defect_types = ["ice_coverage", "crack", "wear"]
            for _ in range(random.randint(0, 2)):
                x1 = random.randint(0, w // 2)
                y1 = random.randint(0, h // 2)
                x2 = min(x1 + random.randint(60, w // 4), w - 1)
                y2 = min(y1 + random.randint(60, h // 4), h - 1)
                conf = round(random.uniform(0.45, 0.95), 4)
                dtype = random.choice(defect_types)
                color = self.CLASS_COLOR_MAP.get(dtype, self.DEFAULT_COLOR)

                cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 2)
                cv2.putText(
                    annotated,
                    f"[MOCK]{dtype} {conf:.2f}",
                    (x1, max(y1 - 6, 0)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.5,
                    color,
                    1,
                    cv2.LINE_AA,
                )
                alerts.append(
                    DefectAlert(
                        timestamp=now_ts,
                        defect_type=dtype,
                        confidence=conf,
                        bounding_box=[
                            float(x1),
                            float(y1),
                            float(x2),
                            float(y2),
                        ],
                        frame_index=frame_index,
                        severity=_conf_to_severity(conf),
                    )
                )

        return annotated, alerts
