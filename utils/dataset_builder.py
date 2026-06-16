"""
utils/dataset_builder.py
========================
数据集自动划分与配置生成器

功能：
    - 扫描原始图片目录，匹配对应的 YOLO txt 标注文件
    - 按 8:1:1 比例随机划分为 train / val / test 三个子集
    - 将文件复制到标准 YOLOv8 目录结构
    - 自动生成项目根目录下的 data.yaml 配置文件

使用示例：
    python utils/dataset_builder.py --input_dir data/raw --output_dir datasets/IceBreaker

作者：破冰智眼团队
"""

from __future__ import annotations

import random
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import yaml
from loguru import logger

# ---------------------------------------------------------------------------
# 常量定义
# ---------------------------------------------------------------------------

# 支持的图片文件扩展名（小写）
SUPPORTED_EXTENSIONS: frozenset[str] = frozenset({".jpg", ".jpeg", ".png", ".bmp"})

# 默认类别配置（冰雪覆盖、裂纹、磨损）
DEFAULT_NC: int = 3
DEFAULT_NAMES: List[str] = ["ice_coverage", "crack", "wear"]

# 默认划分比例 (train, val, test)
DEFAULT_RATIOS: Tuple[float, float, float] = (0.8, 0.1, 0.1)


# ---------------------------------------------------------------------------
# 内部数据结构
# ---------------------------------------------------------------------------

@dataclass
class DatasetSplit:
    """存储划分后的三个子集，每个元素为 (图片路径, 标注路径) 元组。"""

    train: List[Tuple[Path, Path]] = field(default_factory=list)
    val: List[Tuple[Path, Path]] = field(default_factory=list)
    test: List[Tuple[Path, Path]] = field(default_factory=list)

    @property
    def total(self) -> int:
        """返回三个子集的文件对总数。"""
        return len(self.train) + len(self.val) + len(self.test)

    def to_counts(self) -> Dict[str, int]:
        """返回各子集文件数量的字典，便于日志输出。"""
        return {
            "train": len(self.train),
            "val": len(self.val),
            "test": len(self.test),
        }


# ---------------------------------------------------------------------------
# 核心函数
# ---------------------------------------------------------------------------

def find_valid_pairs(input_dir: Path) -> List[Tuple[Path, Path]]:
    """
    扫描输入目录，返回所有有效的 (图片路径, 标注路径) 配对列表。

    规则：
        - 图片文件扩展名必须在 SUPPORTED_EXTENSIONS 中
        - 每张图片必须有同名的 .txt 标注文件（位于同一目录）
        - 不匹配的文件（有图无标注，或有标注无图）输出 WARNING 并跳过

    Args:
        input_dir: 原始数据目录路径（应同时包含图片和 .txt 标注文件）

    Returns:
        有效配对列表，每个元素为 (image_path, label_path)

    Raises:
        FileNotFoundError: 输入目录不存在
    """
    if not input_dir.exists():
        logger.error(f"输入目录不存在：{input_dir}")
        raise FileNotFoundError(f"输入目录不存在：{input_dir}")

    # 收集所有图片文件（递归扫描，支持子目录）
    image_files: Dict[str, Path] = {}
    for ext in SUPPORTED_EXTENSIONS:
        for img_path in input_dir.rglob(f"*{ext}"):
            image_files[img_path.stem] = img_path
        # 同时处理大写扩展名（如 .JPG）
        for img_path in input_dir.rglob(f"*{ext.upper()}"):
            image_files[img_path.stem] = img_path

    # 收集所有标注文件
    label_files: Dict[str, Path] = {
        lbl_path.stem: lbl_path
        for lbl_path in input_dir.rglob("*.txt")
    }

    valid_pairs: List[Tuple[Path, Path]] = []

    # 检查有图无标注的情况
    images_without_labels = set(image_files.keys()) - set(label_files.keys())
    for stem in sorted(images_without_labels):
        logger.warning(
            f"图片文件缺少对应标注，已跳过：{image_files[stem].name}"
        )

    # 检查有标注无图的情况
    labels_without_images = set(label_files.keys()) - set(image_files.keys())
    for stem in sorted(labels_without_images):
        logger.warning(
            f"标注文件缺少对应图片，已跳过：{label_files[stem].name}"
        )

    # 构建有效配对
    common_stems = set(image_files.keys()) & set(label_files.keys())
    for stem in sorted(common_stems):
        valid_pairs.append((image_files[stem], label_files[stem]))

    logger.debug(
        f"扫描完成：共找到 {len(valid_pairs)} 个有效配对，"
        f"跳过 {len(images_without_labels)} 张无标注图片，"
        f"跳过 {len(labels_without_images)} 个无图片标注"
    )

    return valid_pairs


def split_pairs(
    pairs: List[Tuple[Path, Path]],
    ratios: Tuple[float, float, float] = DEFAULT_RATIOS,
    seed: int = 42,
) -> DatasetSplit:
    """
    将配对列表按指定比例随机划分为 train / val / test 三个子集。

    Args:
        pairs:  有效的 (图片路径, 标注路径) 配对列表
        ratios: (train比例, val比例, test比例)，三者之和应为 1.0
        seed:   随机种子，保证可复现性

    Returns:
        DatasetSplit 对象，包含三个子集
    """
    # 验证比例之和
    assert abs(sum(ratios) - 1.0) < 1e-6, f"比例之和必须为 1.0，当前为 {sum(ratios)}"

    shuffled = list(pairs)
    random.seed(seed)
    random.shuffle(shuffled)

    n = len(shuffled)
    n_train = int(n * ratios[0])
    n_val = int(n * ratios[1])
    # test 取剩余部分，避免因浮点截断导致文件丢失
    n_test = n - n_train - n_val

    return DatasetSplit(
        train=shuffled[:n_train],
        val=shuffled[n_train : n_train + n_val],
        test=shuffled[n_train + n_val :],
    )


def copy_split_files(
    split: DatasetSplit,
    output_base: Path,
) -> None:
    """
    将划分后的文件复制到标准 YOLOv8 目录结构：
        output_base/
            train/images/  train/labels/
            val/images/    val/labels/
            test/images/   test/labels/

    Args:
        split:       DatasetSplit 对象
        output_base: 输出根目录（如 datasets/IceBreaker）
    """
    subsets: Dict[str, List[Tuple[Path, Path]]] = {
        "train": split.train,
        "val": split.val,
        "test": split.test,
    }

    for subset_name, pairs in subsets.items():
        img_dir = output_base / subset_name / "images"
        lbl_dir = output_base / subset_name / "labels"
        img_dir.mkdir(parents=True, exist_ok=True)
        lbl_dir.mkdir(parents=True, exist_ok=True)

        for img_path, lbl_path in pairs:
            shutil.copy2(img_path, img_dir / img_path.name)
            shutil.copy2(lbl_path, lbl_dir / lbl_path.name)

    logger.debug(f"文件复制完成，输出目录：{output_base}")


def generate_data_yaml(
    output_base: Path,
    project_root: Optional[Path] = None,
    nc: int = DEFAULT_NC,
    names: Optional[List[str]] = None,
) -> Path:
    """
    在项目根目录生成标准 YOLOv8 data.yaml 配置文件。

    生成的 data.yaml 示例：
        path: datasets/IceBreaker
        train: train/images
        val: val/images
        test: test/images
        nc: 3
        names: [ice_coverage, crack, wear]

    Args:
        output_base:  数据集根目录（如 datasets/IceBreaker）
        project_root: 项目根目录，data.yaml 将写入此处；默认为当前工作目录
        nc:           类别数量
        names:        类别名称列表；默认使用 DEFAULT_NAMES

    Returns:
        生成的 data.yaml 文件路径

    Raises:
        IOError: 文件写入失败
    """
    if names is None:
        names = DEFAULT_NAMES

    if project_root is None:
        project_root = Path.cwd()

    yaml_path = project_root / "data.yaml"

    # 使用相对路径，确保在不同机器上可移植
    try:
        relative_base = output_base.relative_to(project_root)
    except ValueError:
        # 如果 output_base 不在 project_root 下，使用绝对路径
        relative_base = output_base

    data_config: Dict = {
        "path": str(relative_base),
        "train": "train/images",
        "val": "val/images",
        "test": "test/images",
        "nc": nc,
        "names": names,
    }

    try:
        with open(yaml_path, "w", encoding="utf-8") as f:
            yaml.dump(data_config, f, allow_unicode=True, default_flow_style=False)
        logger.info(f"data.yaml 已生成：{yaml_path}")
    except OSError as e:
        logger.error(f"data.yaml 写入失败：{e}")
        raise IOError(f"data.yaml 写入失败：{e}") from e

    return yaml_path


def build_dataset(
    input_dir: str | Path,
    output_dir: str | Path = "datasets/IceBreaker",
    ratios: Tuple[float, float, float] = DEFAULT_RATIOS,
    nc: int = DEFAULT_NC,
    names: Optional[List[str]] = None,
    seed: int = 42,
) -> Dict[str, int]:
    """
    数据集构建主入口函数。

    完整流程：
        1. 验证输入目录存在
        2. 扫描并匹配有效的图片-标注配对
        3. 随机划分为 train / val / test
        4. 复制文件到标准目录结构
        5. 生成 data.yaml

    Args:
        input_dir:  原始数据目录（包含图片和 .txt 标注文件）
        output_dir: 输出数据集根目录，默认 datasets/IceBreaker
        ratios:     (train, val, test) 划分比例，默认 (0.8, 0.1, 0.1)
        nc:         类别数量，默认 3
        names:      类别名称列表，默认 ['ice_coverage', 'crack', 'wear']
        seed:       随机种子，默认 42

    Returns:
        各子集文件数量统计字典，如 {'train': 800, 'val': 100, 'test': 100}

    Raises:
        FileNotFoundError: 输入目录不存在，或目录中无有效图片-标注配对
    """
    input_path = Path(input_dir)
    output_path = Path(output_dir)

    logger.info(f"开始构建数据集：输入目录={input_path}，输出目录={output_path}")

    # 步骤 1：扫描有效配对（内部会验证目录存在性）
    pairs = find_valid_pairs(input_path)

    # 步骤 2：验证是否有有效配对
    if not pairs:
        logger.error(f"输入目录中未找到任何有效的图片-标注配对：{input_path}")
        raise FileNotFoundError(
            f"输入目录中未找到任何有效的图片-标注配对：{input_path}"
        )

    logger.info(f"共找到 {len(pairs)} 个有效配对，开始按 {ratios} 比例划分")

    # 步骤 3：随机划分
    split = split_pairs(pairs, ratios=ratios, seed=seed)

    # 步骤 4：复制文件
    copy_split_files(split, output_path)

    # 步骤 5：生成 data.yaml
    generate_data_yaml(output_base=output_path, nc=nc, names=names)

    # 输出统计日志
    counts = split.to_counts()
    logger.info(
        f"数据集构建完成 | "
        f"train: {counts['train']} | "
        f"val: {counts['val']} | "
        f"test: {counts['test']} | "
        f"合计: {split.total}"
    )

    return counts


# ---------------------------------------------------------------------------
# 命令行入口
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import argparse

    # 配置 loguru：同时输出到控制台和日志文件
    logger.add(
        "logs/dataset_builder_{time:YYYY-MM-DD}.log",
        rotation="1 day",
        retention="7 days",
        level="DEBUG",
        encoding="utf-8",
        format="{time:YYYY-MM-DD HH:mm:ss.SSS} | {level:<8} | {name}:{function}:{line} | {message}",
    )

    parser = argparse.ArgumentParser(
        description="破冰智眼 - 数据集自动划分与配置生成器"
    )
    parser.add_argument(
        "--input_dir",
        type=str,
        required=True,
        help="原始数据目录路径（包含图片和 YOLO txt 标注文件）",
    )
    parser.add_argument(
        "--output_dir",
        type=str,
        default="datasets/IceBreaker",
        help="输出数据集根目录（默认：datasets/IceBreaker）",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="随机种子，用于保证划分可复现（默认：42）",
    )

    args = parser.parse_args()

    try:
        result = build_dataset(
            input_dir=args.input_dir,
            output_dir=args.output_dir,
            seed=args.seed,
        )
        logger.info(f"执行成功，划分结果：{result}")
    except FileNotFoundError as e:
        logger.error(f"执行失败：{e}")
        raise SystemExit(1)
