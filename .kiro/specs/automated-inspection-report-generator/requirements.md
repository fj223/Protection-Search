# 需求文档

## 简介

《自动化运维巡检报告生成系统》是《破冰智眼》中俄跨境班列缺陷检测系统的第6步功能模块。该模块负责生成标准化的Excel格式巡检报告,支持中英双语表头以契合中俄跨境及世界职业院校技能大赛的国际化要求,并通过自动化高亮标识高危缺陷,提升运维人员的决策效率。

---

## 词汇表

- **Report_Generator（报告生成器）**：负责生成Excel格式巡检报告的核心Python模块
- **Inspection_Log（巡检日志）**：包含检测时间、车厢编号、缺陷类型、置信度、危险等级、运维建议等字段的结构化数据记录
- **Bilingual_Header（双语表头）**：Excel表头同时包含中文和英文,格式为"中文 English",如"车厢编号 Train Carriage No."
- **Critical_Highlight（高危高亮）**：对危险等级为"高危 (Critical)"的行自动填充浅红色背景的视觉标识功能
- **Defect_Type（缺陷类型）**：列车缺陷的分类,包括覆冰(ice_coverage)、裂纹(crack)、磨损(wear)三种
- **Risk_Level（危险等级）**：缺陷的严重程度分级,包括高危(Critical)、中危(Medium)、低危(Low)三个等级
- **Confidence（置信度）**：AI模型对检测结果的概率估计值,范围[0.0, 1.0]
- **Cross_Border_Train（跨境班列）**：中俄跨境铁路运输列车,如哈尔滨-莫斯科编组

---

## 需求

### 需求 1：独立报告生成脚本

**用户故事：** 作为运维工程师,我希望有一个独立的Python脚本可以一键生成巡检报告,以便在不启动整个系统的情况下快速导出运维数据。

#### 验收标准

1. THE Report_Generator SHALL 作为独立脚本存放于 `utils/report_generator.py` 路径。
2. THE Report_Generator SHALL 包含 `if __name__ == '__main__':` 入口防护,确保可直接通过 `python utils/report_generator.py` 命令执行。
3. THE Report_Generator SHALL 在脚本末尾自动执行一次报告生成测试,无需额外参数。
4. THE Report_Generator SHALL 使用详细的中文注释说明每个函数和关键代码段的用途。

---

### 需求 2：模拟巡检日志数据生成

**用户故事：** 作为算法工程师,我希望系统能模拟生成真实的中俄跨境班列巡检数据,以便在没有实际检测数据时也能演示报告功能。

#### 验收标准

1. THE Report_Generator SHALL 使用 `pandas` 库生成模拟巡检日志数据。
2. THE Inspection_Log SHALL 包含以下必需字段:序号、检测时间、车厢编号、缺陷类型、置信度、危险等级、运维建议。
3. WHEN 生成车厢编号时,THE Report_Generator SHALL 使用中俄跨境班列的真实编组格式,如"哈尔滨-莫斯科-01"、"哈尔滨-莫斯科-02"等。
4. WHEN 生成缺陷类型时,THE Report_Generator SHALL 从"覆冰 (Ice Coverage)"、"裂纹 (Crack)"、"磨损 (Wear)"三种类型中随机选择。
5. WHEN 生成置信度时,THE Report_Generator SHALL 生成范围在[0.70, 0.99]之间的浮点数,保留两位小数。
6. WHEN 生成危险等级时,THE Report_Generator SHALL 从"高危 (Critical)"、"中危 (Medium)"、"低危 (Low)"三个等级中随机选择。
7. WHEN 生成运维建议时,THE Report_Generator SHALL 根据缺陷类型和危险等级提供对应的中英双语建议文本。
8. THE Report_Generator SHALL 生成不少于20条模拟巡检记录,以展示完整的报告效果。

---

### 需求 3：国际化双语表头

**用户故事：** 作为国际赛项评委,我希望Excel报告的表头同时包含中英文,以便中俄两国运维人员都能快速理解报告内容。

#### 验收标准

1. THE Report_Generator SHALL 为Excel文件的所有列生成中英双语表头,格式为"中文 English"。
2. THE Bilingual_Header SHALL 包含以下列名:
   - "序号 No."
   - "检测时间 Detection Time"
   - "车厢编号 Train Carriage No."
   - "缺陷类型 Defect Type"
   - "置信度 Confidence"
   - "危险等级 Risk Level"
   - "运维建议 Maintenance Advice"
3. THE Report_Generator SHALL 确保表头文本在Excel中完整显示,不被截断。

---

### 需求 4：Excel文件导出

**用户故事：** 作为运维工程师,我希望报告以Excel格式导出,以便使用Microsoft Excel或WPS等常用工具打开和编辑。

#### 验收标准

1. THE Report_Generator SHALL 使用 `openpyxl` 引擎将巡检数据导出为Excel文件。
2. THE Report_Generator SHALL 将生成的Excel文件命名为 `IceBreaker_Inspection_Report.xlsx`。
3. THE Report_Generator SHALL 将Excel文件保存在项目根目录下。
4. IF Excel文件已存在,THEN THE Report_Generator SHALL 覆盖原文件并输出提示信息。
5. THE Report_Generator SHALL 在文件导出成功后输出包含文件路径的确认消息。

---

### 需求 5：高危缺陷自动高亮

**用户故事：** 作为运维主管,我希望高危缺陷在报告中自动标红,以便快速识别需要优先处理的问题。

#### 验收标准

1. WHEN 危险等级字段值为"高危 (Critical)"时,THE Report_Generator SHALL 将该行的所有单元格背景色设置为浅红色。
2. THE Critical_Highlight SHALL 使用 `openpyxl.styles.PatternFill` 实现,填充颜色代码为 `FFC7CE`(浅红色)。
3. THE Critical_Highlight SHALL 应用于整行,包括序号、检测时间、车厢编号、缺陷类型、置信度、危险等级、运维建议所有列。
4. THE Report_Generator SHALL 保持非高危行(中危、低危)的默认白色背景,不进行额外样式设置。
5. THE Report_Generator SHALL 在应用高亮样式后,确保单元格内文本仍清晰可读。

---

### 需求 6：代码质量与可维护性

**用户故事：** 作为团队技术负责人,我希望代码具有良好的可读性和可维护性,以便后续功能扩展和团队协作。

#### 验收标准

1. THE Report_Generator SHALL 使用标准Python类型提示(type hints)声明所有函数的参数和返回类型。
2. THE Report_Generator SHALL 为每个函数编写详细的中文文档字符串(docstring),说明功能、参数、返回值。
3. THE Report_Generator SHALL 在关键代码段添加中文行内注释,解释业务逻辑。
4. THE Report_Generator SHALL 遵循PEP 8代码风格规范,保持一致的缩进和命名约定。
5. THE Report_Generator SHALL 将数据生成、样式设置、文件导出等功能拆分为独立函数,保持单一职责原则。

---

### 需求 7：自动化测试执行

**用户故事：** 作为质量保证工程师,我希望脚本在每次运行时自动执行一次完整的报告生成流程,以便验证功能正常工作。

#### 验收标准

1. WHEN 脚本通过 `python utils/report_generator.py` 直接执行时,THE Report_Generator SHALL 自动调用报告生成函数。
2. THE Report_Generator SHALL 在控制台输出执行进度信息,包括"开始生成报告"、"数据生成完成"、"Excel文件已保存"等关键步骤。
3. THE Report_Generator SHALL 在执行完成后输出成功消息,包含生成的记录数量和文件路径。
4. IF 执行过程中发生异常,THEN THE Report_Generator SHALL 捕获异常并输出清晰的错误信息,说明失败原因。

---

### 需求 8：依赖库管理

**用户故事：** 作为部署工程师,我希望明确知道该模块需要哪些Python依赖库,以便在新环境中快速安装。

#### 验收标准

1. THE Report_Generator SHALL 依赖 `pandas` 库进行数据处理,版本要求 `>= 1.3.0`。
2. THE Report_Generator SHALL 依赖 `openpyxl` 库进行Excel文件操作,版本要求 `>= 3.0.0`。
3. THE Report_Generator SHALL 在脚本顶部通过注释或文档字符串明确列出所需依赖库及版本要求。
4. IF 缺少必需依赖库,THEN THE Report_Generator SHALL 在导入时抛出 `ImportError` 并提示用户安装缺失的库。
