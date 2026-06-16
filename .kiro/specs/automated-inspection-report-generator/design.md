# 技术设计文档

## 概述

《自动化运维巡检报告生成系统》是一个独立的Python模块，负责生成标准化的Excel格式巡检报告。该系统支持中英双语表头以满足中俄跨境班列的国际化需求，并通过自动化高亮标识高危缺陷，提升运维人员的决策效率。

### 设计目标

- **独立性**：作为独立脚本运行，无需依赖整个系统
- **国际化**：支持中英双语表头，满足跨境运维需求
- **可视化**：自动高亮高危缺陷，提升信息识别效率
- **可维护性**：清晰的模块划分，详细的中文注释
- **可测试性**：支持自动化测试和验证

---

## 架构设计

### 系统架构

系统采用分层架构，将数据生成、处理、导出和样式应用分离为独立模块：

```mermaid
graph TB
    A[主流程控制模块] --> B[数据生成模块]
    A --> C[双语表头处理模块]
    A --> D[Excel导出模块]
    A --> E[样式处理模块]
    
    B --> F[pandas DataFrame]
    C --> F
    F --> D
    D --> G[openpyxl Workbook]
    E --> G
    G --> H[IceBreaker_Inspection_Report.xlsx]
    
    style A fill:#e1f5ff
    style B fill:#fff4e1
    style C fill:#fff4e1
    style D fill:#fff4e1
    style E fill:#fff4e1
    style H fill:#e8f5e9
```

### 模块职责

| 模块名称 | 职责描述 | 主要函数 |
|---------|---------|---------|
| **数据生成模块** | 生成模拟巡检日志数据 | `generate_inspection_data()` |
| **双语表头处理模块** | 生成中英双语列名 | `get_bilingual_columns()` |
| **Excel导出模块** | 将DataFrame导出为Excel文件 | `export_to_excel()` |
| **样式处理模块** | 应用高危行高亮样式 | `apply_critical_highlight()` |
| **主流程控制模块** | 协调各模块完成报告生成 | `generate_report()` |

---

## 数据模型

### 巡检日志数据结构

巡检日志使用pandas DataFrame存储，包含以下字段：

| 字段名（中文） | 字段名（英文） | 数据类型 | 取值范围/示例 | 说明 |
|--------------|--------------|---------|--------------|------|
| 序号 | No. | int | 1, 2, 3, ... | 记录序号，从1开始 |
| 检测时间 | Detection Time | str | "2024-01-15 08:30:00" | ISO格式时间字符串 |
| 车厢编号 | Train Carriage No. | str | "哈尔滨-莫斯科-01" | 中俄跨境班列编组格式 |
| 缺陷类型 | Defect Type | str | "覆冰 (Ice Coverage)" | 三种类型之一 |
| 置信度 | Confidence | float | 0.70 ~ 0.99 | 保留两位小数 |
| 危险等级 | Risk Level | str | "高危 (Critical)" | 三个等级之一 |
| 运维建议 | Maintenance Advice | str | "立即停运检修..." | 中英双语建议文本 |

### 缺陷类型枚举

```python
DEFECT_TYPES = [
    "覆冰 (Ice Coverage)",
    "裂纹 (Crack)",
    "磨损 (Wear)"
]
```

### 危险等级枚举

```python
RISK_LEVELS = [
    "高危 (Critical)",
    "中危 (Medium)",
    "低危 (Low)"
]
```

### 运维建议映射

运维建议根据缺陷类型和危险等级动态生成：

| 缺陷类型 | 危险等级 | 运维建议（中英双语） |
|---------|---------|-------------------|
| 覆冰 | 高危 | 立即停运检修，清除覆冰层 / Immediate shutdown for ice removal |
| 覆冰 | 中危 | 加强监控，计划除冰作业 / Enhanced monitoring, schedule de-icing |
| 覆冰 | 低危 | 持续观察，常规维护 / Continue observation, routine maintenance |
| 裂纹 | 高危 | 紧急更换部件，禁止运行 / Emergency part replacement, no operation |
| 裂纹 | 中危 | 限速运行，尽快修复 / Speed limit, repair ASAP |
| 裂纹 | 低危 | 记录跟踪，定期检查 / Record and track, regular inspection |
| 磨损 | 高危 | 立即更换磨损部件 / Immediate replacement of worn parts |
| 磨损 | 中危 | 计划维护，监控磨损进展 / Scheduled maintenance, monitor wear progress |
| 磨损 | 低危 | 正常使用，按周期保养 / Normal use, periodic maintenance |

---

## 组件和接口

### 1. 数据生成模块

#### 函数签名

```python
def generate_inspection_data(num_records: int = 20) -> pd.DataFrame:
    """
    生成模拟巡检日志数据
    
    Args:
        num_records: 生成的记录数量，默认20条
        
    Returns:
        包含巡检数据的pandas DataFrame
    """
```

#### 实现逻辑

1. 生成序号：使用 `range(1, num_records + 1)`
2. 生成检测时间：
   - 基准时间：当前时间
   - 随机偏移：-7天到0天之间
   - 格式化：`"%Y-%m-%d %H:%M:%S"`
3. 生成车厢编号：
   - 格式：`f"哈尔滨-莫斯科-{i:02d}"`
   - 范围：01 ~ 20
4. 生成缺陷类型：从 `DEFECT_TYPES` 随机选择
5. 生成置信度：`round(random.uniform(0.70, 0.99), 2)`
6. 生成危险等级：从 `RISK_LEVELS` 随机选择
7. 生成运维建议：根据缺陷类型和危险等级查表获取

#### 数据生成示例

```python
{
    "序号": 1,
    "检测时间": "2024-01-15 08:30:00",
    "车厢编号": "哈尔滨-莫斯科-01",
    "缺陷类型": "覆冰 (Ice Coverage)",
    "置信度": 0.95,
    "危险等级": "高危 (Critical)",
    "运维建议": "立即停运检修，清除覆冰层 / Immediate shutdown for ice removal"
}
```

### 2. 双语表头处理模块

#### 函数签名

```python
def get_bilingual_columns() -> List[str]:
    """
    获取中英双语列名列表
    
    Returns:
        双语列名列表，格式为 "中文 English"
    """
```

#### 返回值

```python
[
    "序号 No.",
    "检测时间 Detection Time",
    "车厢编号 Train Carriage No.",
    "缺陷类型 Defect Type",
    "置信度 Confidence",
    "危险等级 Risk Level",
    "运维建议 Maintenance Advice"
]
```

### 3. Excel导出模块

#### 函数签名

```python
def export_to_excel(
    df: pd.DataFrame,
    filename: str = "IceBreaker_Inspection_Report.xlsx",
    output_dir: Path = Path(".")
) -> Path:
    """
    将DataFrame导出为Excel文件
    
    Args:
        df: 包含巡检数据的DataFrame
        filename: 输出文件名，默认 "IceBreaker_Inspection_Report.xlsx"
        output_dir: 输出目录，默认当前目录
        
    Returns:
        生成的Excel文件完整路径
        
    Raises:
        IOError: 文件写入失败
    """
```

#### 实现逻辑

1. 构建完整输出路径：`output_path = output_dir / filename`
2. 使用pandas导出：`df.to_excel(output_path, engine='openpyxl', index=False)`
3. 检查文件是否存在，输出确认信息
4. 返回文件路径

### 4. 样式处理模块

#### 函数签名

```python
def apply_critical_highlight(
    excel_path: Path,
    risk_column_name: str = "危险等级 Risk Level",
    critical_value: str = "高危 (Critical)"
) -> None:
    """
    为高危行应用浅红色背景高亮
    
    Args:
        excel_path: Excel文件路径
        risk_column_name: 危险等级列名
        critical_value: 高危标识值
        
    Raises:
        FileNotFoundError: Excel文件不存在
        ValueError: 找不到指定的危险等级列
    """
```

#### 实现逻辑

1. 使用openpyxl加载工作簿：`wb = load_workbook(excel_path)`
2. 获取活动工作表：`ws = wb.active`
3. 定义浅红色填充样式：
   ```python
   red_fill = PatternFill(
       start_color="FFC7CE",
       end_color="FFC7CE",
       fill_type="solid"
   )
   ```
4. 查找危险等级列索引：
   - 遍历第一行（表头）
   - 找到匹配 `risk_column_name` 的列
5. 遍历数据行（从第2行开始）：
   - 检查危险等级列的值
   - 如果等于 `critical_value`，对该行所有单元格应用 `red_fill`
6. 保存工作簿：`wb.save(excel_path)`

#### 样式效果

- **高危行**：所有单元格背景色为 `#FFC7CE`（浅红色）
- **非高危行**：保持默认白色背景

### 5. 主流程控制模块

#### 函数签名

```python
def generate_report(
    num_records: int = 20,
    output_dir: Path = Path(".")
) -> Dict[str, Any]:
    """
    生成完整的巡检报告（主入口函数）
    
    Args:
        num_records: 生成的记录数量，默认20条
        output_dir: 输出目录，默认当前目录
        
    Returns:
        执行结果字典，包含：
        - success: bool，是否成功
        - file_path: Path，生成的文件路径
        - record_count: int，生成的记录数量
        - message: str，执行消息
        
    Raises:
        Exception: 执行过程中的任何异常
    """
```

#### 执行流程

```mermaid
sequenceDiagram
    participant Main as 主流程
    participant DataGen as 数据生成模块
    participant Header as 双语表头模块
    participant Export as Excel导出模块
    participant Style as 样式处理模块
    
    Main->>Main: 输出"开始生成报告"
    Main->>DataGen: generate_inspection_data(num_records)
    DataGen-->>Main: DataFrame
    Main->>Main: 输出"数据生成完成"
    
    Main->>Header: get_bilingual_columns()
    Header-->>Main: 双语列名列表
    Main->>Main: 重命名DataFrame列
    
    Main->>Export: export_to_excel(df, filename, output_dir)
    Export-->>Main: excel_path
    Main->>Main: 输出"Excel文件已保存"
    
    Main->>Style: apply_critical_highlight(excel_path)
    Style-->>Main: None
    Main->>Main: 输出"高危行高亮完成"
    
    Main->>Main: 返回执行结果
```

#### 返回值示例

```python
{
    "success": True,
    "file_path": Path("IceBreaker_Inspection_Report.xlsx"),
    "record_count": 20,
    "message": "报告生成成功：20条记录已保存至 IceBreaker_Inspection_Report.xlsx"
}
```

---

## 错误处理

### 异常类型和处理策略

| 异常类型 | 触发场景 | 处理策略 |
|---------|---------|---------|
| `ImportError` | 缺少pandas或openpyxl依赖 | 捕获并提示用户安装缺失的库 |
| `FileNotFoundError` | Excel文件不存在（样式处理时） | 输出错误信息，终止执行 |
| `ValueError` | 找不到危险等级列 | 输出错误信息，跳过样式处理 |
| `IOError` | Excel文件写入失败 | 捕获并输出详细错误信息 |
| `PermissionError` | 文件被占用（如Excel已打开） | 提示用户关闭文件后重试 |
| `Exception` | 其他未预期异常 | 捕获并输出完整堆栈信息 |

### 错误处理示例

```python
try:
    result = generate_report(num_records=20)
    print(result["message"])
except ImportError as e:
    print(f"依赖库缺失：{e}")
    print("请运行：pip install pandas>=1.3.0 openpyxl>=3.0.0")
except PermissionError:
    print("文件被占用，请关闭Excel后重试")
except Exception as e:
    print(f"报告生成失败：{e}")
    import traceback
    traceback.print_exc()
```

---

## 测试策略

### 测试方法

本系统采用**双重测试策略**：

1. **单元测试**：验证各模块的具体功能和边界条件
2. **属性测试**：验证数据生成和处理的通用属性

### 单元测试覆盖

| 测试模块 | 测试用例 | 验证内容 |
|---------|---------|---------|
| 数据生成 | `test_generate_inspection_data_count` | 生成指定数量的记录 |
| 数据生成 | `test_generate_inspection_data_columns` | 包含所有必需字段 |
| 数据生成 | `test_confidence_range` | 置信度在[0.70, 0.99]范围内 |
| 数据生成 | `test_defect_types_valid` | 缺陷类型在枚举范围内 |
| 数据生成 | `test_risk_levels_valid` | 危险等级在枚举范围内 |
| 双语表头 | `test_bilingual_columns_format` | 列名格式为"中文 English" |
| 双语表头 | `test_bilingual_columns_count` | 返回7个列名 |
| Excel导出 | `test_export_to_excel_file_exists` | 文件成功创建 |
| Excel导出 | `test_export_to_excel_content` | 内容与DataFrame一致 |
| 样式处理 | `test_critical_highlight_applied` | 高危行背景色为FFC7CE |
| 样式处理 | `test_non_critical_no_highlight` | 非高危行无背景色 |
| 主流程 | `test_generate_report_success` | 完整流程执行成功 |
| 主流程 | `test_generate_report_return_value` | 返回值包含所有必需字段 |

### 属性测试（Property-Based Testing）

由于本系统主要涉及数据生成和格式化，属性测试的适用性有限。但以下场景可以使用属性测试：

#### 适用场景

1. **数据生成的一致性**：验证生成的数据始终满足约束条件
2. **双语表头格式**：验证列名格式始终正确
3. **置信度范围**：验证所有生成的置信度都在有效范围内

#### 不适用场景

- **Excel文件导出**：涉及文件I/O，不适合属性测试
- **样式应用**：涉及openpyxl库的副作用操作
- **UI渲染效果**：视觉效果无法通过属性测试验证

### 测试配置

- **单元测试框架**：pytest
- **属性测试框架**：hypothesis（如果使用属性测试）
- **测试覆盖率目标**：≥ 85%
- **测试数据**：使用固定随机种子保证可复现性

### 集成测试

执行完整的端到端测试：

1. 运行 `python utils/report_generator.py`
2. 验证控制台输出包含所有关键步骤
3. 验证生成的Excel文件存在
4. 手动打开Excel文件，检查：
   - 双语表头格式正确
   - 数据完整性
   - 高危行高亮效果

---

## 正确性属性

*属性是指在系统所有有效执行中都应该成立的特征或行为——本质上是关于系统应该做什么的形式化陈述。属性是人类可读规范和机器可验证正确性保证之间的桥梁。*

### 属性测试适用性评估

本系统主要涉及以下功能：
1. **数据生成**：使用pandas生成模拟数据
2. **Excel导出**：使用openpyxl导出文件（文件I/O操作）
3. **样式应用**：修改Excel单元格样式（副作用操作）
4. **双语表头处理**：字符串格式化

**评估结论**：

✅ **适合属性测试的部分**：
- 数据生成的约束验证（置信度范围、枚举值有效性）
- 双语表头格式验证
- 数据结构的一致性

❌ **不适合属性测试的部分**：
- Excel文件I/O操作（涉及外部文件系统）
- openpyxl样式应用（副作用操作，难以验证）
- 视觉效果验证（高亮颜色需要人工检查）

**决策**：本系统**部分适用**属性测试。我们将为数据生成和格式验证编写属性测试，但Excel导出和样式处理将使用示例测试和集成测试。

### 属性测试前置分析

基于需求文档的验收标准，我们分析每个标准的可测试性：

#### 需求 2：模拟巡检日志数据生成

**2.5 置信度范围验证**
- **思路**：对于任意生成的巡检记录，其置信度字段必须在[0.70, 0.99]范围内，且保留两位小数
- **分类**：PROPERTY
- **测试策略**：生成随机数量的记录，验证所有置信度值都满足范围和精度约束

**2.4 缺陷类型有效性**
- **思路**：对于任意生成的巡检记录，其缺陷类型必须是三种预定义类型之一
- **分类**：PROPERTY
- **测试策略**：生成随机记录，验证所有缺陷类型都在枚举集合中

**2.6 危险等级有效性**
- **思路**：对于任意生成的巡检记录，其危险等级必须是三个预定义等级之一
- **分类**：PROPERTY
- **测试策略**：生成随机记录，验证所有危险等级都在枚举集合中

**2.7 运维建议一致性**
- **思路**：对于任意生成的巡检记录，其运维建议必须与缺陷类型和危险等级的组合相匹配
- **分类**：PROPERTY
- **测试策略**：生成随机记录，验证运维建议与缺陷类型+危险等级的映射关系一致

**2.8 记录数量验证**
- **思路**：当请求生成N条记录时，系统必须返回恰好N条记录
- **分类**：PROPERTY
- **测试策略**：生成随机数量的记录（1-100），验证返回的DataFrame行数等于请求数量

#### 需求 3：国际化双语表头

**3.1 双语表头格式**
- **思路**：对于所有列名，必须符合"中文 English"格式（中间有一个空格）
- **分类**：PROPERTY
- **测试策略**：验证每个列名都包含空格分隔符，且分隔符前后都有非空内容

**3.2 表头完整性**
- **思路**：必须包含7个预定义的列名，不多不少
- **分类**：EXAMPLE
- **测试策略**：使用具体示例验证列名列表的长度和内容

#### 需求 4：Excel文件导出

**4.1-4.5 文件导出功能**
- **思路**：涉及文件I/O操作，不适合属性测试
- **分类**：INTEGRATION
- **测试策略**：使用集成测试验证文件创建、命名、覆盖等行为

#### 需求 5：高危缺陷自动高亮

**5.1-5.5 样式应用功能**
- **思路**：涉及openpyxl的副作用操作和视觉效果，不适合属性测试
- **分类**：INTEGRATION
- **测试策略**：使用集成测试验证样式应用，可能需要人工检查视觉效果

#### 需求 6：代码质量与可维护性

**6.1-6.5 代码规范**
- **思路**：这些是代码组织和文档要求，不是功能性需求
- **分类**：不可测试（通过代码审查验证）

#### 需求 7：自动化测试执行

**7.1-7.4 脚本执行**
- **思路**：这是集成测试场景，验证完整流程
- **分类**：INTEGRATION
- **测试策略**：端到端测试

#### 需求 8：依赖库管理

**8.1-8.4 依赖管理**
- **思路**：这是环境配置要求，不是功能性需求
- **分类**：SMOKE
- **测试策略**：单次导入测试

### 属性反思与去重

在编写正确性属性之前，我们需要识别并消除冗余：

**潜在冗余分析**：

1. **缺陷类型有效性** 和 **危险等级有效性** 是独立的约束，不冗余
2. **运维建议一致性** 依赖于缺陷类型和危险等级，但验证的是不同的属性（映射关系而非枚举值），不冗余
3. **置信度范围验证** 包含两个子约束（范围和精度），可以合并为一个属性
4. **记录数量验证** 是独立的结构性属性，不冗余

**结论**：所有识别的属性都提供独特的验证价值，无需合并或删除。

### 正确性属性定义

#### 属性 1：置信度约束

*对于任意*生成的巡检记录集合，所有记录的置信度字段必须满足：(1) 数值在[0.70, 0.99]闭区间内，(2) 保留两位小数（即 `round(confidence, 2) == confidence`）

**验证需求**：需求 2.5

#### 属性 2：缺陷类型枚举约束

*对于任意*生成的巡检记录集合，所有记录的缺陷类型字段必须属于预定义的三种类型之一：{"覆冰 (Ice Coverage)", "裂纹 (Crack)", "磨损 (Wear)"}

**验证需求**：需求 2.4

#### 属性 3：危险等级枚举约束

*对于任意*生成的巡检记录集合，所有记录的危险等级字段必须属于预定义的三个等级之一：{"高危 (Critical)", "中危 (Medium)", "低危 (Low)"}

**验证需求**：需求 2.6

#### 属性 4：运维建议映射一致性

*对于任意*生成的巡检记录，其运维建议字段必须与该记录的（缺陷类型，危险等级）组合在预定义映射表中的值完全匹配

**验证需求**：需求 2.7

#### 属性 5：记录数量保持性

*对于任意*正整数N（1 ≤ N ≤ 1000），调用数据生成函数请求N条记录时，返回的DataFrame必须包含恰好N行数据

**验证需求**：需求 2.8

#### 属性 6：双语表头格式一致性

*对于所有*双语列名，必须符合正则表达式模式 `^.+\s.+$`（即至少包含一个空格，且空格前后都有非空字符），以确保"中文 English"格式的一致性

**验证需求**：需求 3.1

---

## 依赖管理

### 核心依赖

| 库名称 | 版本要求 | 用途 | 安装命令 |
|-------|---------|------|---------|
| pandas | >= 1.3.0 | 数据处理和DataFrame操作 | `pip install pandas>=1.3.0` |
| openpyxl | >= 3.0.0 | Excel文件读写和样式设置 | `pip install openpyxl>=3.0.0` |

### 开发依赖（可选）

| 库名称 | 版本要求 | 用途 | 安装命令 |
|-------|---------|------|---------|
| pytest | >= 7.0.0 | 单元测试框架 | `pip install pytest>=7.0.0` |
| hypothesis | >= 6.0.0 | 属性测试框架 | `pip install hypothesis>=6.0.0` |
| pytest-cov | >= 3.0.0 | 测试覆盖率报告 | `pip install pytest-cov>=3.0.0` |

### 依赖检查机制

在脚本顶部添加依赖检查：

```python
"""
依赖要求：
- pandas >= 1.3.0
- openpyxl >= 3.0.0

安装命令：
pip install pandas>=1.3.0 openpyxl>=3.0.0
"""

try:
    import pandas as pd
    import openpyxl
    from openpyxl.styles import PatternFill
except ImportError as e:
    print(f"依赖库缺失：{e}")
    print("请运行以下命令安装依赖：")
    print("pip install pandas>=1.3.0 openpyxl>=3.0.0")
    raise SystemExit(1)
```

---

## 实现细节

### 代码组织结构

```
utils/report_generator.py
├── 导入声明和依赖检查
├── 常量定义
│   ├── DEFECT_TYPES
│   ├── RISK_LEVELS
│   └── MAINTENANCE_ADVICE_MAP
├── 类型提示定义
├── 辅助函数
│   ├── get_maintenance_advice()
│   └── get_bilingual_columns()
├── 核心功能函数
│   ├── generate_inspection_data()
│   ├── export_to_excel()
│   └── apply_critical_highlight()
├── 主流程函数
│   └── generate_report()
└── 脚本入口
    └── if __name__ == '__main__':
```

### 关键算法

#### 1. 时间戳生成算法

```python
from datetime import datetime, timedelta
import random

def generate_random_timestamp() -> str:
    """生成过去7天内的随机时间戳"""
    base_time = datetime.now()
    random_offset = timedelta(
        days=random.randint(0, 7),
        hours=random.randint(0, 23),
        minutes=random.randint(0, 59)
    )
    timestamp = base_time - random_offset
    return timestamp.strftime("%Y-%m-%d %H:%M:%S")
```

#### 2. 运维建议查询算法

```python
def get_maintenance_advice(defect_type: str, risk_level: str) -> str:
    """
    根据缺陷类型和危险等级获取运维建议
    
    使用嵌套字典实现O(1)查询复杂度
    """
    MAINTENANCE_ADVICE_MAP = {
        "覆冰 (Ice Coverage)": {
            "高危 (Critical)": "立即停运检修，清除覆冰层 / Immediate shutdown for ice removal",
            "中危 (Medium)": "加强监控，计划除冰作业 / Enhanced monitoring, schedule de-icing",
            "低危 (Low)": "持续观察，常规维护 / Continue observation, routine maintenance"
        },
        "裂纹 (Crack)": {
            "高危 (Critical)": "紧急更换部件，禁止运行 / Emergency part replacement, no operation",
            "中危 (Medium)": "限速运行，尽快修复 / Speed limit, repair ASAP",
            "低危 (Low)": "记录跟踪，定期检查 / Record and track, regular inspection"
        },
        "磨损 (Wear)": {
            "高危 (Critical)": "立即更换磨损部件 / Immediate replacement of worn parts",
            "中危 (Medium)": "计划维护，监控磨损进展 / Scheduled maintenance, monitor wear progress",
            "低危 (Low)": "正常使用，按周期保养 / Normal use, periodic maintenance"
        }
    }
    
    return MAINTENANCE_ADVICE_MAP.get(defect_type, {}).get(
        risk_level,
        "请联系技术支持 / Contact technical support"
    )
```

#### 3. 高危行识别算法

```python
def find_critical_rows(worksheet, risk_column_index: int) -> List[int]:
    """
    识别所有高危行的行号
    
    Args:
        worksheet: openpyxl工作表对象
        risk_column_index: 危险等级列的索引（1-based）
        
    Returns:
        高危行号列表（1-based，不包括表头）
    """
    critical_rows = []
    
    # 从第2行开始（跳过表头）
    for row_idx in range(2, worksheet.max_row + 1):
        cell_value = worksheet.cell(row_idx, risk_column_index).value
        if cell_value == "高危 (Critical)":
            critical_rows.append(row_idx)
    
    return critical_rows
```

### 性能优化

1. **批量样式应用**：
   - 使用openpyxl的单次保存机制，避免多次I/O
   - 预先创建PatternFill对象，避免重复实例化

2. **内存管理**：
   - 对于大量记录（>1000条），考虑使用生成器模式
   - 及时释放DataFrame引用

3. **随机数生成**：
   - 使用numpy的向量化操作加速批量随机数生成
   - 示例：`np.random.uniform(0.70, 0.99, size=num_records)`

### 代码风格规范

遵循PEP 8标准：

- **缩进**：4个空格
- **行长度**：最大88字符（Black格式化器标准）
- **命名约定**：
  - 函数和变量：`snake_case`
  - 常量：`UPPER_SNAKE_CASE`
  - 类名：`PascalCase`
- **文档字符串**：使用Google风格
- **类型提示**：所有公共函数必须包含类型提示

---

## 部署和使用

### 安装步骤

1. **克隆项目**（如果适用）：
   ```bash
   git clone <repository_url>
   cd <project_directory>
   ```

2. **安装依赖**：
   ```bash
   pip install pandas>=1.3.0 openpyxl>=3.0.0
   ```

3. **验证安装**：
   ```bash
   python -c "import pandas; import openpyxl; print('依赖安装成功')"
   ```

### 使用方法

#### 方法 1：直接运行脚本

```bash
python utils/report_generator.py
```

**预期输出**：
```
开始生成巡检报告...
数据生成完成：20条记录
Excel文件已保存：IceBreaker_Inspection_Report.xlsx
高危行高亮完成
报告生成成功！
```

#### 方法 2：作为模块导入

```python
from utils.report_generator import generate_report

# 生成默认报告（20条记录）
result = generate_report()
print(result["message"])

# 生成自定义数量的记录
result = generate_report(num_records=50)
print(f"生成了 {result['record_count']} 条记录")
```

#### 方法 3：自定义输出目录

```python
from pathlib import Path
from utils.report_generator import generate_report

# 指定输出目录
output_dir = Path("reports")
output_dir.mkdir(exist_ok=True)

result = generate_report(num_records=30, output_dir=output_dir)
print(f"文件已保存至：{result['file_path']}")
```

### 输出文件说明

生成的Excel文件包含以下特征：

1. **文件名**：`IceBreaker_Inspection_Report.xlsx`
2. **工作表名**：默认为"Sheet"（可在后续版本中自定义）
3. **表头行**：第1行，包含中英双语列名
4. **数据行**：从第2行开始
5. **样式**：高危行（危险等级为"高危 (Critical)"）背景色为浅红色（#FFC7CE）

### 故障排查

| 问题 | 可能原因 | 解决方案 |
|-----|---------|---------|
| `ImportError: No module named 'pandas'` | 未安装pandas | 运行 `pip install pandas>=1.3.0` |
| `ImportError: No module named 'openpyxl'` | 未安装openpyxl | 运行 `pip install openpyxl>=3.0.0` |
| `PermissionError: [Errno 13]` | Excel文件已打开 | 关闭Excel文件后重试 |
| 高亮样式未生效 | openpyxl版本过低 | 升级到 `openpyxl>=3.0.0` |
| 中文显示乱码 | 编码问题 | 确保使用UTF-8编码保存脚本 |

---

## 未来扩展

### 短期优化（v1.1）

1. **自定义输出文件名**：支持通过参数指定文件名
2. **日志记录**：集成logging模块，记录详细执行日志
3. **配置文件支持**：通过YAML/JSON配置缺陷类型和运维建议
4. **多工作表支持**：按危险等级分别生成多个工作表

### 中期扩展（v2.0）

1. **真实数据接入**：从数据库或API读取实际检测数据
2. **图表生成**：使用openpyxl生成缺陷分布饼图和趋势折线图
3. **邮件发送**：自动将报告发送给指定运维人员
4. **多语言支持**：支持俄语、英语等多种语言

### 长期规划（v3.0）

1. **Web界面**：开发基于Flask/FastAPI的Web管理界面
2. **定时任务**：集成APScheduler实现定时报告生成
3. **数据分析**：集成机器学习模型，预测缺陷趋势
4. **移动端支持**：开发移动端报告查看应用

---

## 附录

### A. 完整函数签名列表

```python
# 数据生成模块
def generate_inspection_data(num_records: int = 20) -> pd.DataFrame: ...

# 双语表头模块
def get_bilingual_columns() -> List[str]: ...

# Excel导出模块
def export_to_excel(
    df: pd.DataFrame,
    filename: str = "IceBreaker_Inspection_Report.xlsx",
    output_dir: Path = Path(".")
) -> Path: ...

# 样式处理模块
def apply_critical_highlight(
    excel_path: Path,
    risk_column_name: str = "危险等级 Risk Level",
    critical_value: str = "高危 (Critical)"
) -> None: ...

# 辅助函数
def get_maintenance_advice(defect_type: str, risk_level: str) -> str: ...

# 主流程模块
def generate_report(
    num_records: int = 20,
    output_dir: Path = Path(".")
) -> Dict[str, Any]: ...
```

### B. 数据样例

完整的20条记录样例（部分展示）：

| 序号 No. | 检测时间 Detection Time | 车厢编号 Train Carriage No. | 缺陷类型 Defect Type | 置信度 Confidence | 危险等级 Risk Level | 运维建议 Maintenance Advice |
|---------|------------------------|---------------------------|-------------------|------------------|-------------------|---------------------------|
| 1 | 2024-01-15 08:30:00 | 哈尔滨-莫斯科-01 | 覆冰 (Ice Coverage) | 0.95 | 高危 (Critical) | 立即停运检修，清除覆冰层 / Immediate shutdown for ice removal |
| 2 | 2024-01-14 14:20:00 | 哈尔滨-莫斯科-02 | 裂纹 (Crack) | 0.88 | 中危 (Medium) | 限速运行，尽快修复 / Speed limit, repair ASAP |
| 3 | 2024-01-13 10:15:00 | 哈尔滨-莫斯科-03 | 磨损 (Wear) | 0.76 | 低危 (Low) | 正常使用，按周期保养 / Normal use, periodic maintenance |

### C. 参考资料

1. **pandas官方文档**：https://pandas.pydata.org/docs/
2. **openpyxl官方文档**：https://openpyxl.readthedocs.io/
3. **PEP 8代码风格指南**：https://peps.python.org/pep-0008/
4. **Python类型提示指南**：https://docs.python.org/3/library/typing.html
5. **pytest测试框架**：https://docs.pytest.org/
6. **hypothesis属性测试**：https://hypothesis.readthedocs.io/

---

## 变更历史

| 版本 | 日期 | 作者 | 变更内容 |
|-----|------|------|---------|
| 1.0 | 2024-01-20 | 破冰智眼团队 | 初始版本，完成核心功能设计 |

---

**文档状态**：✅ 已完成  
**审核状态**：⏳ 待审核  
**下一步**：创建任务列表（tasks.md）
