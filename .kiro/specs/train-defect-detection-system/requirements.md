# 需求文档

## 简介

《破冰智眼》是一套面向中俄跨境班列的 AI 多模态视觉缺陷预警与运维系统。
本文档聚焦于**第 0 步：企业级项目脚手架与基线验证环境**的构建，涵盖标准工程目录结构、核心依赖配置，以及基于 YOLOv8 + OpenCV 的视频流缺陷检测基线类。

---

## 词汇表

- **System（系统）**：破冰智眼整体软件系统
- **TrainDefectDetector**：负责加载模型并对视频流执行目标检测推理的核心 Python 类
- **Model_Loader**：TrainDefectDetector 初始化阶段负责加载预训练权重的子模块
- **Video_Processor**：TrainDefectDetector 中负责逐帧读取、推理、渲染并输出结果的子模块
- **Logger**：系统统一日志记录模块，输出结构化日志
- **BoundingBox**：目标检测结果中标注目标位置的矩形框
- **FPS（每秒帧数）**：视频处理实时性指标，单位为帧/秒
- **Confidence（置信度）**：模型对检测结果的概率估计值，范围 [0.0, 1.0]
- **Scaffold（脚手架）**：项目初始工程目录与配置文件的集合

---

## 需求

### 需求 1：标准工程目录结构

**用户故事：** 作为后端工程师，我希望项目拥有高内聚低耦合的标准目录结构，以便团队成员快速定位代码、数据和配置资源。

#### 验收标准

1. THE System SHALL 提供包含以下顶层目录的工程脚手架：`core/`、`api/`、`models/`、`data/`、`configs/`、`tests/`、`logs/`，每个目录附带简短中文注释说明用途。
2. THE System SHALL 在每个子目录下放置 `__init__.py` 或 `README` 占位文件，确保目录在版本控制中可被追踪。
3. THE System SHALL 在项目根目录提供 `README.md`，说明项目名称、技术栈和快速启动步骤。
4. IF 目录结构缺少任意必要子目录，THEN THE System SHALL 在启动时输出缺失目录的警告日志并自动创建该目录。

---

### 需求 2：核心依赖配置

**用户故事：** 作为 MLOps 工程师，我希望拥有一份完整且版本范围明确的 `requirements.txt`，以便在任意兼容环境中一键复现运行环境。

#### 验收标准

1. THE System SHALL 提供 `requirements.txt`，包含运行 YOLOv8 推理所需的 `ultralytics`、`torch`、`torchvision` 依赖，并标注推荐版本范围。
2. THE System SHALL 在 `requirements.txt` 中包含 `opencv-python`，版本范围不低于 `4.8`。
3. THE System SHALL 在 `requirements.txt` 中包含 `fastapi` 与 `uvicorn[standard]`，版本范围不低于 `0.100`。
4. THE System SHALL 在 `requirements.txt` 中包含 `pydantic`、`python-multipart`、`loguru` 等工程辅助库。
5. IF 安装过程中出现依赖冲突，THEN THE System SHALL 通过版本约束（`>=x.y,<x+1.0`）将冲突范围限制在可解析区间内。

---

### 需求 3：TrainDefectDetector 类——模型加载

**用户故事：** 作为算法工程师，我希望 `TrainDefectDetector` 在初始化时可靠地加载预训练模型，以便后续推理调用无需重复加载权重。

#### 验收标准

1. WHEN `TrainDefectDetector` 被实例化且模型文件存在，THE Model_Loader SHALL 将 `yolov8n.pt` 权重加载至内存，并通过 Logger 输出加载成功的 INFO 日志。
2. WHEN `TrainDefectDetector` 被实例化且未指定模型路径，THE Model_Loader SHALL 使用默认路径 `models/yolov8n.pt`。
3. IF 模型文件路径不存在，THEN THE Model_Loader SHALL 抛出 `FileNotFoundError` 并通过 Logger 输出包含文件路径的 ERROR 日志。
4. IF 模型文件存在但内容损坏或格式不兼容，THEN THE Model_Loader SHALL 捕获底层异常，封装为 `RuntimeError`，并通过 Logger 输出包含原始异常信息的 ERROR 日志。
5. THE `TrainDefectDetector.__init__` SHALL 使用标准 Python 类型提示声明所有参数与返回类型。

---

### 需求 4：TrainDefectDetector 类——视频流处理

**用户故事：** 作为算法工程师，我希望 `process_video` 方法能逐帧读取本地视频文件并执行目标检测推理，以便验证模型在真实视频数据上的基线性能。

#### 验收标准

1. WHEN `process_video` 被调用且视频文件存在，THE Video_Processor SHALL 使用 `cv2.VideoCapture` 打开指定本地视频路径（不调用摄像头设备）。
2. WHILE 视频帧读取成功，THE Video_Processor SHALL 对每一帧执行 YOLOv8 推理并获取检测结果。
3. WHILE 推理结果包含检测目标，THE Video_Processor SHALL 在帧图像上绘制 BoundingBox 及对应 Confidence 数值（保留两位小数）。
4. WHILE 视频帧读取成功，THE Video_Processor SHALL 实时计算当前 FPS 并以醒目颜色（绿色，BGR: 0,255,0）将 FPS 数值绘制在画面左上角，字体大小不小于 1.0。
5. WHEN 视频所有帧处理完毕，THE Video_Processor SHALL 释放 `cv2.VideoCapture` 资源并通过 Logger 输出处理完成的 INFO 日志（包含总帧数与平均 FPS）。
6. IF 视频文件路径不存在，THEN THE Video_Processor SHALL 抛出 `FileNotFoundError` 并通过 Logger 输出包含路径信息的 ERROR 日志。
7. IF `cv2.VideoCapture` 打开视频后无法读取任何帧，THEN THE Video_Processor SHALL 抛出 `RuntimeError` 并通过 Logger 输出 ERROR 日志。
8. IF 推理过程中发生任意未预期异常，THEN THE Video_Processor SHALL 捕获该异常，通过 Logger 输出包含帧编号与异常信息的 ERROR 日志，并继续处理后续帧（跳过当前帧）。
9. THE `process_video` 方法 SHALL 使用标准 Python 类型提示声明参数 `video_path: str` 与返回类型 `None`。

---

### 需求 5：日志规范

**用户故事：** 作为运维工程师，我希望系统输出结构化、分级的日志，以便快速定位线上问题。

#### 验收标准

1. THE Logger SHALL 支持 DEBUG、INFO、WARNING、ERROR 四个日志级别。
2. THE Logger SHALL 在每条日志中包含时间戳（精确到毫秒）、日志级别、模块名称和消息内容。
3. THE Logger SHALL 将日志同时输出至控制台（stdout）和 `logs/` 目录下的日志文件。
4. IF 日志文件写入失败，THEN THE Logger SHALL 降级为仅控制台输出，并输出一条 WARNING 日志说明降级原因。

---

### 需求 6：FastAPI 基线路由

**用户故事：** 作为后端工程师，我希望系统提供最小可用的 FastAPI 健康检查接口，以便验证服务可正常启动并响应 HTTP 请求。

#### 验收标准

1. THE System SHALL 在 `api/` 目录下提供 FastAPI 应用实例，包含 `GET /health` 端点。
2. WHEN `GET /health` 被调用，THE System SHALL 返回 HTTP 200 及 JSON 响应体 `{"status": "ok", "service": "train-defect-detection-system"}`。
3. THE System SHALL 提供 `main.py` 入口文件，使用 `uvicorn` 启动 FastAPI 应用，默认监听 `0.0.0.0:8000`。
4. IF FastAPI 应用启动失败（如端口被占用），THEN THE System SHALL 通过 Logger 输出包含错误原因的 ERROR 日志并退出进程，退出码为非零值。

---

### 需求 7：数据集自动划分与配置生成器 (utils/dataset_builder.py)

**用户故事：** 作为算法工程师，我希望有一个自动化脚本将原始图片和 YOLO 格式标注文件按比例划分为训练/验证/测试集，并自动生成 data.yaml，以便快速建立标准化的模型迭代流水线。

#### 验收标准

1. THE dataset_builder SHALL 接受原始数据输入目录路径作为参数，将图片与对应 YOLO txt 标注文件按 8:1:1 比例随机划分到 `datasets/IceBreaker/train`、`val`、`test` 子目录下。
2. THE dataset_builder SHALL 在划分完成后，自动在项目根目录生成标准 YOLOv8 `data.yaml` 文件，包含 `train`/`val`/`test` 路径、`nc`（类别数，预设 3）、`names`（预设 `['ice_coverage', 'crack', 'wear']`）。
3. IF 原始目录中存在图片文件但缺少对应的 txt 标注文件（或反之），THEN THE dataset_builder SHALL 输出 WARNING 日志列出不匹配的文件，并跳过这些文件继续处理其余配对。
4. IF 原始输入目录不存在或为空，THEN THE dataset_builder SHALL 抛出 `FileNotFoundError` 并输出 ERROR 日志。
5. THE dataset_builder SHALL 支持常见图片格式：`.jpg`、`.jpeg`、`.png`、`.bmp`。
6. THE dataset_builder SHALL 使用 `loguru` 输出结构化日志，记录划分结果（各集合文件数量）。

---

### 需求 8：核心训练脚本 (core/train_model.py)

**用户故事：** 作为算法工程师，我希望有一个企业级训练入口脚本，能加载 data.yaml 和预训练权重并启动 YOLOv8 训练，以便快速验证模型迭代效果。

#### 验收标准

1. THE train_model SHALL 加载项目根目录下的 `data.yaml` 和 `models/yolov8n.pt` 预训练权重，使用 `ultralytics.YOLO` 启动训练。
2. THE train_model SHALL 设置初始超参数：`epochs=50`、`imgsz=640`、`batch=16`，并在注释中说明如何根据显存调整 `batch` 值。
3. THE train_model SHALL 包含 `if __name__ == '__main__':` 入口防护，确保在 Windows 多进程环境下不触发 DataLoader 子进程错误。
4. IF 训练过程中发生 `torch.cuda.OutOfMemoryError` 或 `KeyboardInterrupt`，THEN THE train_model SHALL 捕获异常，通过 Logger 输出 ERROR 日志，并尝试保存最后的安全检查点（调用 `trainer.save_model()` 或等效方法）。
5. THE train_model SHALL 使用标准 Python 类型提示，并附带详尽的中文注释。
6. THE train_model SHALL 在训练完成后通过 Logger 输出包含最佳权重保存路径的 INFO 日志。
