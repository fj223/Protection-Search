# 需求文档

## 简介

《MQTT物联网软硬联动系统》是《破冰智眼》中俄跨境班列缺陷检测系统的第7步功能模块。该模块通过工业级MQTT协议实现AI预警系统与物理硬件设备的实时联动，当检测到高危缺陷时自动触发控制室的物理警报设备（警示灯、蜂鸣器），展示网络化、智能化的闭环控制能力，满足世界职业院校技能大赛对工业物联网应用的考核要求。

---

## 词汇表

- **MQTT_Broker（MQTT代理服务器）**：负责接收、过滤和分发MQTT消息的中间件服务器，本系统使用公共Broker `broker.emqx.io`
- **Publisher（发布者）**：MQTT架构中负责发送消息的客户端，本系统中指AI预警推送端
- **Subscriber（订阅者）**：MQTT架构中负责接收消息的客户端，本系统中指硬件模拟终端
- **Topic（主题）**：MQTT消息的路由标识符，本系统使用 `icebreaker/station_01/alarms`
- **AIAlertPublisher（AI预警推送端）**：模拟FastAPI后端的发布者类，负责将检测到的高危缺陷信息打包为JSON并发布到Broker
- **HardwareAlarmController（硬件警报控制器）**：模拟控制室物理设备的订阅者类，负责监听Topic并触发物理警报
- **Defect_Severity（缺陷严重程度）**：缺陷的危险等级分类，包括critical（高危）、medium（中危）、low（低危）
- **Closed_Loop_Control（闭环控制）**：从AI检测→网络传输→硬件响应的完整自动化控制链路
- **Hardware_Simulation（硬件模拟）**：使用控制台彩色输出模拟真实物理设备（警示灯、蜂鸣器）的行为

---

## 需求

### 需求 1：独立物联网通信模拟脚本

**用户故事：** 作为系统集成工程师，我希望有一个独立的Python脚本可以模拟完整的MQTT物联网通信流程，以便在不启动整个系统的情况下验证软硬联动功能。

#### 验收标准

1. THE MQTT_Broker SHALL 作为独立脚本存放于 `utils/mqtt_hardware_sim.py` 路径。
2. THE MQTT_Broker SHALL 包含 `if __name__ == '__main__':` 入口防护，确保可直接通过 `python utils/mqtt_hardware_sim.py` 命令执行。
3. THE MQTT_Broker SHALL 在脚本末尾自动执行一次完整的闭环测试，无需额外参数。
4. THE MQTT_Broker SHALL 使用详细的中文注释说明每个类、函数和关键代码段的用途。
5. THE MQTT_Broker SHALL 在脚本顶部通过注释明确列出所需依赖库：`paho-mqtt >= 1.6.0`。

---

### 需求 2：工业级MQTT通信架构

**用户故事：** 作为物联网工程师，我希望系统使用标准MQTT协议和公共Broker进行通信，以便快速验证功能并为后续接入真实工业设备做准备。

#### 验收标准

1. THE MQTT_Broker SHALL 使用 `paho-mqtt` 库实现MQTT客户端功能。
2. THE MQTT_Broker SHALL 连接到免费公共Broker `broker.emqx.io`，端口 `1883`（非加密连接）。
3. THE MQTT_Broker SHALL 定义通信主题为 `icebreaker/station_01/alarms`，用于传输警报消息。
4. THE MQTT_Broker SHALL 使用QoS级别1（至少一次传递）确保消息可靠性。
5. IF Broker连接失败，THEN THE MQTT_Broker SHALL 输出包含失败原因的ERROR日志并抛出 `ConnectionError`。
6. THE MQTT_Broker SHALL 在成功连接到Broker后输出包含Broker地址和Topic的INFO日志。

---

### 需求 3：硬件模拟终端（订阅者）

**用户故事：** 作为控制室运维人员，我希望系统能模拟物理警报设备的行为，当收到高危警报时在控制台显示醒目的警报信息，以便验证硬件联动功能。

#### 验收标准

1. THE HardwareAlarmController SHALL 作为MQTT订阅者类，监听Topic `icebreaker/station_01/alarms`。
2. WHEN HardwareAlarmController收到JSON消息且 `severity` 字段值为 `"critical"`，THE HardwareAlarmController SHALL 在控制台输出醒目的警报信息。
3. THE HardwareAlarmController SHALL 使用ANSI转义字符实现红底白字的彩色输出，格式为 `\033[41;37;1m`（红色背景、白色文字、加粗）。
4. THE HardwareAlarmController SHALL 输出的警报信息包含：🚨 emoji、"[硬件联动]"标签、"收到高危指令！"、"控制室红色物理警报灯已开启！"、"蜂鸣器鸣响！"。
5. WHEN HardwareAlarmController收到JSON消息且 `severity` 字段值不为 `"critical"`，THE HardwareAlarmController SHALL 输出普通INFO日志，不触发彩色警报。
6. THE HardwareAlarmController SHALL 在成功订阅Topic后输出包含Topic名称的INFO日志。
7. IF 收到的消息无法解析为JSON格式，THEN THE HardwareAlarmController SHALL 输出WARNING日志并跳过该消息。
8. THE HardwareAlarmController SHALL 在消息处理完成后输出包含完整消息内容的DEBUG日志。

---

### 需求 4：AI预警推送端（发布者）

**用户故事：** 作为AI算法工程师，我希望有一个发布者类可以将检测到的缺陷数据打包为JSON并发送到MQTT Broker，以便触发硬件设备的联动响应。

#### 验收标准

1. THE AIAlertPublisher SHALL 作为MQTT发布者类，连接到Broker `broker.emqx.io`。
2. THE AIAlertPublisher SHALL 提供 `trigger_hardware_alarm(defect_info: dict)` 方法，接受包含缺陷信息的字典参数。
3. WHEN `trigger_hardware_alarm` 被调用，THE AIAlertPublisher SHALL 将 `defect_info` 字典序列化为JSON字符串。
4. THE AIAlertPublisher SHALL 将JSON消息发布到Topic `icebreaker/station_01/alarms`，使用QoS级别1。
5. THE AIAlertPublisher SHALL 在消息发布成功后输出包含消息内容的INFO日志。
6. THE AIAlertPublisher SHALL 在 `defect_info` 字典中包含以下必需字段：`severity`（严重程度）、`defect_type`（缺陷类型）、`confidence`（置信度）、`timestamp`（时间戳）、`carriage_no`（车厢编号）。
7. IF 消息发布失败，THEN THE AIAlertPublisher SHALL 输出包含失败原因的ERROR日志并抛出 `RuntimeError`。
8. THE AIAlertPublisher SHALL 使用标准Python类型提示声明所有方法的参数和返回类型。

---

### 需求 5：本地闭环测试

**用户故事：** 作为质量保证工程师，我希望脚本能自动执行完整的闭环测试，模拟从AI检测到硬件响应的全流程，以便验证系统集成正确性。

#### 验收标准

1. THE MQTT_Broker SHALL 在 `if __name__ == '__main__':` 块中使用 `threading` 模块同时启动硬件终端监听线程和AI推送端线程。
2. THE MQTT_Broker SHALL 在硬件终端线程中创建 `HardwareAlarmController` 实例并启动消息监听循环。
3. THE MQTT_Broker SHALL 在AI推送端线程中等待2秒（确保订阅者就绪），然后创建 `AIAlertPublisher` 实例。
4. THE MQTT_Broker SHALL 模拟AI正常巡检场景，先发送一条低危缺陷消息（`severity: "low"`），观察订阅者不触发彩色警报。
5. THE MQTT_Broker SHALL 模拟AI发现高危缺陷场景，发送一条高危消息（`severity: "critical"`，`defect_type: "转向架深度裂纹"`，`confidence: 0.95`），观察订阅者触发红色警报。
6. THE MQTT_Broker SHALL 在测试完成后等待3秒（确保消息处理完成），然后优雅关闭所有MQTT连接。
7. THE MQTT_Broker SHALL 在控制台输出测试流程的关键步骤信息：启动监听、发送低危消息、发送高危消息、测试完成。
8. IF 任意线程发生异常，THEN THE MQTT_Broker SHALL 捕获异常并输出包含异常堆栈的ERROR日志。

---

### 需求 6：异常处理与容错

**用户故事：** 作为系统可靠性工程师，我希望系统具备完善的异常处理机制，以便在网络故障或消息格式错误时不会导致程序崩溃。

#### 验收标准

1. IF Broker连接超时（超过10秒），THEN THE MQTT_Broker SHALL 输出ERROR日志并抛出 `TimeoutError`。
2. IF 订阅者在消息处理过程中发生任意未预期异常，THEN THE HardwareAlarmController SHALL 捕获异常，输出包含异常信息的ERROR日志，并继续监听后续消息。
3. IF 发布者在消息发送过程中发生网络中断，THEN THE AIAlertPublisher SHALL 捕获异常，输出ERROR日志，并尝试重新连接Broker（最多重试3次）。
4. THE MQTT_Broker SHALL 为所有MQTT客户端设置 `clean_session=True`，确保每次连接时清除旧会话状态。
5. THE MQTT_Broker SHALL 为所有MQTT客户端设置 `keepalive=60` 秒，确保长时间空闲时连接不被断开。
6. THE MQTT_Broker SHALL 在程序退出时调用 `client.disconnect()` 和 `client.loop_stop()` 优雅关闭连接。

---

### 需求 7：消息格式规范

**用户故事：** 作为系统架构师，我希望定义标准的JSON消息格式，以便AI系统和硬件设备之间能够可靠地交换结构化数据。

#### 验收标准

1. THE MQTT_Broker SHALL 定义标准JSON消息格式，包含以下字段：
   - `severity`（字符串）：缺陷严重程度，取值为 `"critical"`、`"medium"`、`"low"`
   - `defect_type`（字符串）：缺陷类型，如 `"转向架深度裂纹"`、`"覆冰"`、`"磨损"`
   - `confidence`（浮点数）：AI检测置信度，范围 [0.0, 1.0]
   - `timestamp`（字符串）：检测时间戳，格式为 ISO 8601（如 `"2024-01-15T14:30:00"`）
   - `carriage_no`（字符串）：车厢编号，如 `"哈尔滨-莫斯科-03"`
2. THE MQTT_Broker SHALL 在脚本顶部通过注释或文档字符串提供完整的JSON消息格式示例。
3. THE HardwareAlarmController SHALL 验证收到的JSON消息包含 `severity` 字段，否则输出WARNING日志。
4. THE AIAlertPublisher SHALL 在发送消息前验证 `defect_info` 字典包含所有必需字段，否则抛出 `ValueError`。

---

### 需求 8：代码质量与可维护性

**用户故事：** 作为团队技术负责人，我希望代码具有良好的可读性和可维护性，以便后续功能扩展和团队协作。

#### 验收标准

1. THE MQTT_Broker SHALL 使用标准Python类型提示（type hints）声明所有类方法的参数和返回类型。
2. THE MQTT_Broker SHALL 为每个类和方法编写详细的中文文档字符串（docstring），说明功能、参数、返回值。
3. THE MQTT_Broker SHALL 在关键代码段添加中文行内注释，解释业务逻辑和技术细节。
4. THE MQTT_Broker SHALL 遵循PEP 8代码风格规范，保持一致的缩进和命名约定。
5. THE MQTT_Broker SHALL 将发布者、订阅者、测试逻辑拆分为独立的类和函数，保持单一职责原则。
6. THE MQTT_Broker SHALL 使用常量定义Broker地址、Topic名称、QoS级别等配置项，避免硬编码。

---

### 需求 9：日志规范

**用户故事：** 作为运维工程师，我希望系统输出结构化、分级的日志，以便快速定位问题和追踪消息流转。

#### 验收标准

1. THE MQTT_Broker SHALL 使用Python标准库 `logging` 模块输出日志。
2. THE MQTT_Broker SHALL 支持DEBUG、INFO、WARNING、ERROR四个日志级别。
3. THE MQTT_Broker SHALL 在每条日志中包含时间戳（精确到秒）、日志级别、模块名称和消息内容。
4. THE MQTT_Broker SHALL 将日志输出至控制台（stdout），使用彩色格式提升可读性。
5. THE MQTT_Broker SHALL 在连接建立、消息发送、消息接收、异常捕获等关键节点输出日志。
6. THE MQTT_Broker SHALL 在DEBUG级别输出完整的JSON消息内容，便于调试。

---

### 需求 10：依赖库管理

**用户故事：** 作为部署工程师，我希望明确知道该模块需要哪些Python依赖库，以便在新环境中快速安装。

#### 验收标准

1. THE MQTT_Broker SHALL 依赖 `paho-mqtt` 库进行MQTT通信，版本要求 `>= 1.6.0`。
2. THE MQTT_Broker SHALL 在脚本顶部通过注释明确列出所需依赖库及版本要求。
3. THE MQTT_Broker SHALL 在项目根目录的 `requirements.txt` 中添加 `paho-mqtt>=1.6.0` 依赖项。
4. IF 缺少必需依赖库，THEN THE MQTT_Broker SHALL 在导入时抛出 `ImportError` 并提示用户安装缺失的库。
5. THE MQTT_Broker SHALL 仅使用Python标准库和 `paho-mqtt`，不引入其他第三方依赖，保持轻量化。
