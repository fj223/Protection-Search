# 技术设计文档

## 破冰智眼：面向中俄跨境班列的 AI 多模态视觉缺陷预警与运维系统

---

## 概述

本文档描述《破冰智眼》系统的技术架构与实现设计，覆盖从工程脚手架、数据集构建、模型训练到实时推理与 API 服务的完整技术栈。

系统以 YOLOv8 为核心检测引擎，针对中俄跨境班列在极寒环境下的三类典型缺陷（冰雪覆盖 `ice_coverage`、裂纹 `crack`、磨损 `wear`）进行实时视觉检测与预警。

**技术栈：**
- 推理引擎：`ultralytics` YOLOv8
- 视频处理：`opencv-python >= 4.8`
- API 服务：`FastAPI` + `uvicorn`
- 日志：`loguru`
- 数据验证：`pydantic`
- 深度学习框架：`torch` + `torchvision`

---

## 架构

### 系统整体架构图

```mermaid
graph TB
    subgraph 数据层 DataLayer
        RAW[原始图片 + YOLO标注]
        DS[datasets/IceBreaker/]
        YAML[data.yaml]
    end

    subgraph 工具层 Utils
        DB[utils/dataset_builder.py<br/>数据集划分器]
    end

    subgraph 训练层 Training
        TM[core/train_model.py<br/>训练入口]
        PT[models/yolov8n.pt<br/>预训练权重]
        BEST[runs/detect/train/weights/best.pt<br/>最优权重]
    end

    subgraph 推理层 Inference
        TDD[core/detector.py<br/>TrainDefectDetector]
        VIDEO[本地视频文件]
        RESULT[标注帧输出]
    end

    subgraph 服务层 API
        APP[api/app.py<br/>FastAPI 应用]
        HEALTH[GET /health]
        INFER[POST /detect]
    end

    subgraph 基础设施 Infrastructure
        LOG[logs/ 日志文件]
        CFG[configs/ 配置文件]
        LOGGER[loguru Logger]
    end

    RAW --> DB
    DB --> DS
    DB --> YAML
    DS --> TM
    YAML --> TM
    PT --> TM
    TM --> BEST
    BEST --> TDD
    VIDEO --> TDD
    TDD --> RESULT
    TDD --> APP
    APP --> HEALTH
    APP --> INFER
    LOGGER --> LOG
    TDD -.-> LOGGER
    TM -.-> LOGGER
    DB -.-> LOGGER
    APP -.-> LOGGER
```

### 模块依赖关系

```mermaid
graph LR
    subgraph core
        TDD[detector.py<br/>TrainDefectDetector]
        TM[train_model.py<br/>训练入口]
    end
    subgraph utils
        DB[dataset_builder.py<br/>DatasetBuilder]
    end
    subgraph api
        APP[app.py]
    end
    subgraph shared
        LOG[loguru]
        YOLO[ultralytics.YOLO]
        CV2[opencv-python]
    end

    TDD --> YOLO
    TDD --> CV2
    TDD --> LOG
    TM --> YOLO
    TM --> LOG
    DB --> LOG
    APP --> TDD
    APP --> LOG
```

---

## 模块划分与职责

| 模块 | 文件路径 | 职责 |
|------|----------|------|
| 数据集构建器 | `utils/dataset_builder.py` | 原始数据划分（8:1:1）、data.yaml 生成、不匹配文件过滤 |
| 训练入口 | `core/train_model.py` | YOLOv8 训练启动、超参数配置、异常安全检查点 |
| 缺陷检测器 | `core/detector.py` | 模型加载、视频流逐帧推理、BoundingBox 渲染、FPS 计算 |
| API 服务 | `api/app.py` | FastAPI 应用、健康检查、推理接口 |
| 日志配置 | `configs/logger_config.py` | loguru 统一配置，双输出（控制台 + 文件） |
| 应用入口 | `main.py` | uvicorn 启动入口 |

---

## 关键数据流

### 数据集构建流程（dataset_builder）

```mermaid
sequenceDiagram
    participant CLI as 调用方
    participant DB as DatasetBuilder
    participant FS as 文件系统
    participant LOG as Logger

    CLI->>DB: build_dataset(input_dir, output_dir, ratios)
    DB->>FS: 扫描 input_dir 下所有图片文件
    DB->>DB: 查找每张图片对应的 .txt 标注文件
    alt 存在不匹配文件
        DB->>LOG: WARNING - 列出不匹配文件名
        DB->>DB: 从处理列表中移除不匹配项
    end
    alt 目录不存在或无有效配对
        DB->>LOG: ERROR - 目录不存在或为空
        DB-->>CLI: raise FileNotFoundError
    end
    DB->>DB: random.shuffle(pairs)
    DB->>DB: 按 8:1:1 切分为 train/val/test
    DB->>FS: 复制文件到 datasets/IceBreaker/{train,val,test}/{images,labels}/
    DB->>FS: 写入 data.yaml
    DB->>LOG: INFO - 各集合文件数量统计
    DB-->>CLI: 返回划分结果统计字典
```

### 模型训练流程（train_model）

```mermaid
sequenceDiagram
    participant MAIN as __main__
    participant TM as train_model
    participant YOLO as ultralytics.YOLO
    participant LOG as Logger
    participant FS as 文件系统

    MAIN->>TM: run_training(data_yaml, model_path, epochs, imgsz, batch)
    TM->>FS: 验证 data.yaml 和 model_path 存在
    TM->>YOLO: YOLO(model_path)
    TM->>LOG: INFO - 开始训练，参数摘要
    TM->>YOLO: model.train(data, epochs, imgsz, batch, ...)
    alt 训练正常完成
        YOLO-->>TM: results（含 best.pt 路径）
        TM->>LOG: INFO - 训练完成，最佳权重路径
    else torch.cuda.OutOfMemoryError
        YOLO-->>TM: raise OutOfMemoryError
        TM->>LOG: ERROR - 显存不足
        TM->>YOLO: 尝试 trainer.save_model()
    else KeyboardInterrupt
        TM->>LOG: ERROR - 用户中断训练
        TM->>YOLO: 尝试 trainer.save_model()
    end
```

---

## 核心类/函数签名

### `utils/dataset_builder.py`

```python
from pathlib import Path
from typing import Dict, List, Tuple

# 支持的图片扩展名
SUPPORTED_EXTENSIONS: frozenset[str]

def find_valid_pairs(input_dir: Path) -> List[Tuple[Path, Path]]:
    """
    扫描输入目录，返回所有有效的 (图片路径, 标注路径) 配对列表。
    对不匹配的文件输出 WARNING 日志。
    """

def split_pairs(
    pairs: List[Tuple[Path, Path]],
    ratios: Tuple[float, float, float] = (0.8, 0.1, 0.1),
    seed: int = 42,
) -> Dict[str, List[Tuple[Path, Path]]]:
    """
    将配对列表按指定比例随机划分为 train/val/test 三个子集。
    返回 {'train': [...], 'val': [...], 'test': [...]}
    """

def copy_split_files(
    splits: Dict[str, List[Tuple[Path, Path]]],
    output_base: Path,
) -> None:
    """
    将划分后的文件复制到 output_base/{split}/images/ 和 /labels/ 目录。
    """

def generate_data_yaml(
    output_base: Path,
    nc: int = 3,
    names: List[str] | None = None,
) -> Path:
    """
    在项目根目录生成标准 YOLOv8 data.yaml 文件。
    返回生成文件的路径。
    """

def build_dataset(
    input_dir: str | Path,
    output_dir: str | Path = "datasets/IceBreaker",
    ratios: Tuple[float, float, float] = (0.8, 0.1, 0.1),
    nc: int = 3,
    names: List[str] | None = None,
) -> Dict[str, int]:
    """
    主入口函数：扫描 → 配对 → 划分 → 复制 → 生成 data.yaml。
    返回各集合文件数量统计：{'train': N, 'val': N, 'test': N}
    Raises:
        FileNotFoundError: 输入目录不存在或无有效配对
    """
```

### `core/train_model.py`

```python
from pathlib import Path
from typing import Optional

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
    返回最佳权重文件路径，训练失败时返回 None。
    Raises:
        FileNotFoundError: data.yaml 或模型权重文件不存在
    """
```

---

## 数据模型

### DatasetSplit（内部数据结构）

```python
@dataclass
class DatasetSplit:
    train: List[Tuple[Path, Path]]  # (image_path, label_path) 列表
    val: List[Tuple[Path, Path]]
    test: List[Tuple[Path, Path]]

    @property
    def total(self) -> int:
        return len(self.train) + len(self.val) + len(self.test)

    def to_counts(self) -> Dict[str, int]:
        return {"train": len(self.train), "val": len(self.val), "test": len(self.test)}
```

### data.yaml 结构

```yaml
path: datasets/IceBreaker          # 数据集根目录（相对于项目根）
train: train/images                # 训练集图片目录
val: val/images                    # 验证集图片目录
test: test/images                  # 测试集图片目录
nc: 3                              # 类别数量
names:
  - ice_coverage                   # 冰雪覆盖
  - crack                          # 裂纹
  - wear                           # 磨损
```

---

## 正确性属性

*属性（Property）是在系统所有有效执行中都应成立的特征或行为——本质上是关于系统应做什么的形式化陈述。属性是人类可读规范与机器可验证正确性保证之间的桥梁。*

### 属性 1：数据集划分比例不变量

*对于任意* 包含 N 个有效图片-标注配对的输入目录（N ≥ 10），调用 `build_dataset` 后，train/val/test 三个集合的文件数量之和应等于 N，且各集合比例应分别接近 0.8/0.1/0.1（允许因整除误差产生 ±1 的偏差）。

**验证：需求 7.1**

### 属性 2：data.yaml 序列化完整性

*对于任意* 有效输入目录，`build_dataset` 生成的 `data.yaml` 在被 PyYAML 解析后，应包含 `train`、`val`、`test`、`nc`、`names` 五个必需字段，且 `nc` 值等于 `names` 列表长度。

**验证：需求 7.2**

### 属性 3：不匹配文件过滤不变量

*对于任意* 包含 N 张图片（其中 K 张缺少对应标注文件）的输入目录，`build_dataset` 输出集合的总文件数应等于 N - K，且不匹配文件不应出现在任何输出子目录中。

**验证：需求 7.3**

### 属性 4：多格式图片支持完整性

*对于任意* 包含 `.jpg`、`.jpeg`、`.png`、`.bmp` 四种格式图片（各有对应标注）的输入目录，`build_dataset` 应将所有格式的图片均纳入划分，输出集合总数等于所有格式文件数之和。

**验证：需求 7.5**

---

## 错误处理

| 场景 | 模块 | 异常类型 | 日志级别 | 处理策略 |
|------|------|----------|----------|----------|
| 输入目录不存在 | dataset_builder | `FileNotFoundError` | ERROR | 抛出异常，终止执行 |
| 输入目录为空（无有效配对） | dataset_builder | `FileNotFoundError` | ERROR | 抛出异常，终止执行 |
| 图片无对应标注（或反之） | dataset_builder | — | WARNING | 跳过不匹配文件，继续处理 |
| data.yaml 写入失败 | dataset_builder | `IOError` | ERROR | 抛出异常 |
| 模型权重文件不存在 | train_model | `FileNotFoundError` | ERROR | 抛出异常，终止训练 |
| 显存不足 OOM | train_model | `torch.cuda.OutOfMemoryError` | ERROR | 捕获，尝试保存检查点 |
| 用户中断训练 | train_model | `KeyboardInterrupt` | ERROR | 捕获，尝试保存检查点 |
| 模型文件损坏 | detector | `RuntimeError` | ERROR | 封装原始异常后抛出 |
| 视频帧推理异常 | detector | 任意异常 | ERROR | 记录帧号，跳过当前帧 |
| API 端口占用 | main | `OSError` | ERROR | 输出日志，非零退出码退出 |

---

## 测试策略

### 双轨测试方法

本系统采用**单元测试 + 属性测试**双轨策略：

- **单元测试**：验证具体示例、边界条件和错误处理路径
- **属性测试**：验证跨输入空间的通用不变量（使用 `hypothesis` 库）

### 属性测试配置

- 属性测试库：`hypothesis`（Python 首选 PBT 库）
- 每个属性测试最少运行 **100 次迭代**
- 每个属性测试用注释标注对应设计属性
- 标注格式：`# Feature: train-defect-detection-system, Property {N}: {property_text}`

### 测试文件结构

```
tests/
├── unit/
│   ├── test_dataset_builder.py     # 单元测试：边界条件、错误处理
│   └── test_train_model.py         # 单元测试：mock YOLO 调用验证
└── property/
    └── test_dataset_properties.py  # 属性测试：划分比例、yaml完整性、格式支持
```

### 属性测试覆盖矩阵

| 属性 | 测试文件 | 策略 | 迭代次数 |
|------|----------|------|----------|
| 属性 1：划分比例不变量 | `test_dataset_properties.py` | hypothesis 生成随机配对数量 | ≥100 |
| 属性 2：data.yaml 完整性 | `test_dataset_properties.py` | hypothesis 生成随机类别配置 | ≥100 |
| 属性 3：不匹配文件过滤 | `test_dataset_properties.py` | hypothesis 生成随机缺失比例 | ≥100 |
| 属性 4：多格式支持 | `test_dataset_properties.py` | hypothesis 生成随机格式组合 | ≥100 |

### 单元测试覆盖矩阵

| 场景 | 测试文件 | 类型 |
|------|----------|------|
| 目录不存在 → FileNotFoundError | `test_dataset_builder.py` | EDGE_CASE |
| 空目录 → FileNotFoundError | `test_dataset_builder.py` | EDGE_CASE |
| 日志包含各集合数量 | `test_dataset_builder.py` | EXAMPLE |
| train() 以正确超参数调用 | `test_train_model.py` | EXAMPLE |
| OOM 异常被捕获并记录 | `test_train_model.py` | EDGE_CASE |
| KeyboardInterrupt 被捕获 | `test_train_model.py` | EDGE_CASE |
| 训练完成后输出权重路径日志 | `test_train_model.py` | EXAMPLE |
