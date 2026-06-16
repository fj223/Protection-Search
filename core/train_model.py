"""
core/train_model.py
===================
YOLOv8 核心训练入口脚本

功能：
    - 加载 data.yaml 数据集配置和预训练权重
    - 使用 ultralytics.YOLO 启动训练流程
    - 捕获 OOM 和用户中断异常，尝试保存安全检查点
    - 训练完成后输出最佳权重路径

使用示例：
    python core/train_model.py

    # 或在代码中调用：
    from core.train_model import run_training
    best_weights = run_training(epochs=100, batch=8)

显存调整建议（batch 参数）：
    - 4GB  显存：batch=4  ~ 8
    - 8GB  显存：batch=8  ~ 16
    - 16GB 显存：batch=16 ~ 32
    - 24GB 显存：batch=32 ~ 64
    如遇 OutOfMemoryError，将 batch 减半后重试。

作者：破冰智眼团队
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional

from loguru import logger

# ---------------------------------------------------------------------------
# 日志配置
# ---------------------------------------------------------------------------

# 移除 loguru 默认 handler，统一由此处配置
logger.remove()

# 控制台输出：INFO 及以上级别，带颜色
logger.add(
    sys.stdout,
    level="INFO",
    colorize=True,
    format="<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
           "<level>{level:<8}</level> | "
           "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
           "<level>{message}</level>",
)

# 文件输出：DEBUG 及以上级别，按天轮转，保留 7 天
logger.add(
    "logs/train_{time:YYYY-MM-DD}.log",
    level="DEBUG",
    rotation="1 day",
    retention="7 days",
    encoding="utf-8",
    format="{time:YYYY-MM-DD HH:mm:ss.SSS} | {level:<8} | {name}:{function}:{line} | {message}",
)


# ---------------------------------------------------------------------------
# 核心训练函数
# ---------------------------------------------------------------------------

def run_training(
    data_yaml: str | Path = "data.yaml",
    model_path: str | Path = "models/yolov8n.pt",
    epochs: int = 50,
    imgsz: int = 640,
    batch: int = 16,
    project: str = "runs/detect",
    name: str = "train",
    device: Optional[str] = None,
) -> Optional[Path]:
    """
    启动 YOLOv8 训练流程。

    超参数说明：
        epochs: 训练轮数，默认 50 轮（生产环境建议 100~300）
        imgsz:  输入图片尺寸，默认 640x640（更大尺寸提升精度但增加显存占用）
        batch:  每批次样本数，默认 16
                ⚠️ 显存不足时请减小此值：
                   4GB  显存 → batch=4~8
                   8GB  显存 → batch=8~16
                   16GB 显存 → batch=16~32

    Args:
        data_yaml:  data.yaml 文件路径，默认项目根目录下的 data.yaml
        model_path: 预训练权重路径，默认 models/yolov8n.pt
        epochs:     训练轮数，默认 50
        imgsz:      输入图片尺寸（像素），默认 640
        batch:      批次大小，默认 16（显存不足时减小）
        project:    训练结果保存的父目录，默认 runs/detect
        name:       本次训练的子目录名称，默认 train
        device:     训练设备，如 'cpu'、'0'（GPU 0）、'0,1'（多卡）；
                    None 表示自动选择（有 GPU 则用 GPU）

    Returns:
        训练成功时返回最佳权重文件路径（Path 对象）；
        训练失败（OOM 或中断）时返回 None

    Raises:
        FileNotFoundError: data.yaml 或预训练权重文件不存在
    """
    # ------------------------------------------------------------------
    # 步骤 1：验证必要文件存在
    # ------------------------------------------------------------------
    data_yaml_path = Path(data_yaml)
    model_path_obj = Path(model_path)

    if not data_yaml_path.exists():
        logger.error(f"data.yaml 文件不存在：{data_yaml_path.resolve()}")
        raise FileNotFoundError(f"data.yaml 文件不存在：{data_yaml_path.resolve()}")

    if not model_path_obj.exists():
        logger.error(f"预训练权重文件不存在：{model_path_obj.resolve()}")
        raise FileNotFoundError(
            f"预训练权重文件不存在：{model_path_obj.resolve()}\n"
            f"请运行：python -c \"from ultralytics import YOLO; YOLO('yolov8n.pt')\" 下载权重"
        )

    # ------------------------------------------------------------------
    # 步骤 2：加载模型
    # ------------------------------------------------------------------
    # 延迟导入 ultralytics，避免在未安装时导入本模块就报错
    try:
        from ultralytics import YOLO  # type: ignore[import]
    except ImportError as e:
        logger.error(f"无法导入 ultralytics，请执行 pip install ultralytics：{e}")
        raise

    logger.info(f"加载预训练权重：{model_path_obj}")
    model = YOLO(str(model_path_obj))

    # ------------------------------------------------------------------
    # 步骤 3：输出训练配置摘要
    # ------------------------------------------------------------------
    logger.info(
        f"训练配置摘要 | "
        f"data={data_yaml_path} | "
        f"epochs={epochs} | "
        f"imgsz={imgsz} | "
        f"batch={batch} | "
        f"device={'auto' if device is None else device} | "
        f"project={project}/{name}"
    )

    # ------------------------------------------------------------------
    # 步骤 4：启动训练，捕获异常
    # ------------------------------------------------------------------
    trainer = None  # 用于异常处理时尝试保存检查点

    try:
        results = model.train(
            data=str(data_yaml_path),
            epochs=epochs,
            imgsz=imgsz,
            batch=batch,
            project=project,
            name=name,
            device=device,
            # 额外推荐参数（可按需开启）：
            # patience=50,        # 早停耐心值，连续 N 轮无提升则停止
            # workers=4,          # DataLoader 工作进程数
            # cache=True,         # 缓存图片到内存，加速训练（需要足够 RAM）
            # amp=True,           # 混合精度训练，节省显存
            # resume=False,       # 是否从上次中断处继续训练
        )

        # 获取训练器引用（用于后续可能的检查点保存）
        trainer = model.trainer

    except Exception as exc:
        # 尝试获取 trainer 引用（训练开始后才有）
        try:
            trainer = model.trainer
        except AttributeError:
            trainer = None

        # ------------------------------------------------------------------
        # 异常处理：显存不足
        # ------------------------------------------------------------------
        # 注意：torch.cuda.OutOfMemoryError 是 RuntimeError 的子类
        # 需要通过类名判断，避免在未安装 torch 时引发 ImportError
        exc_type_name = type(exc).__name__
        if exc_type_name == "OutOfMemoryError" or (
            isinstance(exc, RuntimeError) and "out of memory" in str(exc).lower()
        ):
            logger.error(
                f"GPU 显存不足（OutOfMemoryError）！\n"
                f"  当前 batch={batch}，建议将 batch 减小为 {max(1, batch // 2)} 后重试。\n"
                f"  原始错误：{exc}"
            )
            _try_save_checkpoint(trainer, project, name)
            return None

        # ------------------------------------------------------------------
        # 异常处理：用户中断（Ctrl+C）
        # ------------------------------------------------------------------
        if isinstance(exc, KeyboardInterrupt):
            logger.error(
                "训练被用户中断（KeyboardInterrupt）。"
                "正在尝试保存当前检查点..."
            )
            _try_save_checkpoint(trainer, project, name)
            return None

        # 其他未预期异常：记录后重新抛出
        logger.error(f"训练过程中发生未预期异常：{type(exc).__name__}: {exc}")
        raise

    # ------------------------------------------------------------------
    # 步骤 5：训练完成，输出最佳权重路径
    # ------------------------------------------------------------------
    best_weights = _find_best_weights(project, name)

    if best_weights and best_weights.exists():
        logger.info(f"训练完成！最佳权重已保存至：{best_weights.resolve()}")
    else:
        # ultralytics 有时将路径存储在 results 对象中
        logger.info(f"训练完成！结果目录：{Path(project) / name}")
        logger.warning("未能自动定位 best.pt，请手动检查 runs/detect/train/weights/ 目录")

    return best_weights


# ---------------------------------------------------------------------------
# 辅助函数
# ---------------------------------------------------------------------------

def _try_save_checkpoint(trainer: object | None, project: str, name: str) -> None:
    """
    尝试保存当前训练检查点。

    ultralytics Trainer 提供 save_model() 方法保存当前状态。
    若 trainer 为 None 或保存失败，仅记录警告日志，不抛出异常。

    Args:
        trainer: ultralytics Trainer 实例（可能为 None）
        project: 训练结果父目录
        name:    本次训练子目录名称
    """
    if trainer is None:
        logger.warning("训练器未初始化，无法保存检查点")
        return

    try:
        # ultralytics Trainer 的检查点保存方法
        if hasattr(trainer, "save_model"):
            trainer.save_model()  # type: ignore[union-attr]
            save_dir = Path(project) / name / "weights"
            logger.info(f"安全检查点已保存至：{save_dir}")
        else:
            logger.warning("当前 Trainer 版本不支持 save_model()，检查点未保存")
    except Exception as save_exc:
        logger.warning(f"保存检查点时发生错误（非致命）：{save_exc}")


def _find_best_weights(project: str, name: str) -> Optional[Path]:
    """
    在训练结果目录中查找 best.pt 权重文件。

    ultralytics 默认将最佳权重保存在：
        {project}/{name}/weights/best.pt

    Args:
        project: 训练结果父目录
        name:    本次训练子目录名称

    Returns:
        best.pt 的 Path 对象；若不存在则返回 None
    """
    best_path = Path(project) / name / "weights" / "best.pt"
    if best_path.exists():
        return best_path

    # 兼容 ultralytics 自动递增目录名（如 train2, train3）
    parent = Path(project)
    if parent.exists():
        candidates = sorted(parent.glob(f"{name}*/weights/best.pt"))
        if candidates:
            # 返回最新的（按目录名排序取最后一个）
            return candidates[-1]

    return None


# ---------------------------------------------------------------------------
# 命令行入口（Windows 多进程安全防护）
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    # ⚠️ 重要：在 Windows 上，PyTorch DataLoader 使用多进程加载数据。
    # 若没有 if __name__ == '__main__': 保护，子进程会重复执行模块顶层代码，
    # 导致无限递归创建进程（RuntimeError: An attempt has been made to start
    # a new process before the current process has finished its bootstrapping phase）。
    # 因此，所有训练启动代码必须放在此块内。

    try:
        best = run_training(
            data_yaml="data.yaml",
            model_path="models/yolov8n.pt",
            epochs=50,
            imgsz=640,
            # batch=16 适合 8GB 显存；
            # 4GB 显存请改为 batch=8；
            # 16GB 显存可提升至 batch=32
            batch=16,
            project="runs/detect",
            name="train",
            device=None,  # None = 自动选择（有 GPU 用 GPU，否则用 CPU）
        )

        if best is not None:
            logger.info(f"训练流程正常结束，最佳权重：{best}")
        else:
            logger.warning("训练未正常完成，请检查日志")
            sys.exit(1)

    except FileNotFoundError as e:
        logger.error(f"文件缺失，无法启动训练：{e}")
        sys.exit(1)
    except Exception as e:
        logger.error(f"训练启动失败：{type(e).__name__}: {e}")
        sys.exit(1)
