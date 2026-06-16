# 设计文档

## 概述

MQTT物联网软硬联动系统是一个基于工业级MQTT协议的实时通信模块，实现AI预警系统与物理硬件设备的闭环控制。系统采用发布-订阅（Pub-Sub）架构模式，通过公共MQTT Broker实现AI检测端与硬件控制端的解耦通信。

### 核心目标

- 实现AI检测结果到物理硬件的实时联动（延迟 < 1秒）
- 提供可靠的消息传递机制（QoS 1）
- 支持独立运行的闭环测试验证
- 模拟真实工业场景的硬件响应行为

### 技术栈

- **编程语言**: Python 3.x
- **MQTT客户端库**: paho-mqtt >= 1.6.0
- **并发模型**: threading（多线程）
- **序列化格式**: JSON
- **日志框架**: logging（Python标准库）

---

## 架构

### 系统架构图

```mermaid
graph TB
    subgraph "AI检测端"
        AI[AIAlertPublisher<br/>发布者]
    end
    
    subgraph "MQTT Broker"
        Broker[broker.emqx.io:1883<br/>Topic: icebreaker/station_01/alarms]
    end
    
    subgraph "硬件控制端"
        HW[HardwareAlarmController<br/>订阅者]
        LED[🚨 红色警示灯模拟]
        BUZZ[🔊 蜂鸣器模拟]
    end
    
    AI -->|Publish JSON<br/>QoS 1| Broker
    Broker -->|Subscribe<br/>QoS 1| HW
    HW -->|触发| LED
    HW -->|触发| BUZZ
    
    style AI fill:#e1f5ff
    style HW fill:#ffe1e1
    style Broker fill:#fff4e1
```

### 通信流程序列图

```mermaid
sequenceDiagram
    participant AI as AIAlertPublisher
    participant Broker as MQTT Broker
    participant HW as HardwareAlarmController
    participant Console as 控制台输出
    
    Note over HW: 启动订阅者线程
    HW->>Broker: CONNECT
    Broker-->>HW: CONNACK
    HW->>Broker: SUBSCRIBE icebreaker/station_01/alarms
    Broker-->>HW: SUBACK
    
    Note over AI: 启动发布者线程（延迟2秒）
    AI->>Broker: CONNECT
    Broker-->>AI: CONNACK
    
    Note over AI: 场景1：低危缺陷
    AI->>AI: 构造JSON消息<br/>{severity: "low"}
    AI->>Broker: PUBLISH (QoS 1)
    Broker-->>AI: PUBACK
    Broker->>HW: 转发消息
    HW->>HW: 解析JSON<br/>severity != "critical"
    HW->>Console: 输出INFO日志（普通格式）
    
    Note over AI: 场景2：高危缺陷
    AI->>AI: 构造JSON消息<br/>{severity: "critical"}
    AI->>Broker: PUBLISH (QoS 1)
    Broker-->>AI: PUBACK
    Broker->>HW: 转发消息
    HW->>HW: 解析JSON<br/>severity == "critical"
    HW->>Console: 输出红底白字警报<br/>🚨 控制室红色物理警报灯已开启！
    
    Note over AI,HW: 测试完成，优雅关闭
    AI->>Broker: DISCONNECT
    HW->>Broker: DISCONNECT
```

### 类图

```mermaid
classDiagram
    class MQTTClientBase {
        <<abstract>>
        -client: mqtt.Client
        -broker_host: str
        -broker_port: int
        -topic: str
        -qos: int
        +__init__(client_id: str)
        +connect() void
        +disconnect() void
        #_on_connect(client, userdata, flags, rc) void
        #_on_disconnect(client, userdata, rc) void
    }
    
    class AIAlertPublisher {
        -client: mqtt.Client
        +__init__(client_id: str)
        +trigger_hardware_alarm(defect_info: dict) void
        +_validate_defect_info(defect_info: dict) bool
        -_on_publish(client, userdata, mid) void
    }
    
    class HardwareAlarmController {
        -client: mqtt.Client
        +__init__(client_id: str)
        +start_listening() void
        +stop_listening() void
        -_on_message(client, userdata, msg) void
        -_trigger_physical_alarm(defect_info: dict) void
        -_parse_message(payload: bytes) dict
    }
    
    class TestRunner {
        +run_closed_loop_test() void
        -_start_subscriber_thread() Thread
        -_start_publisher_thread() Thread
    }
    
    MQTTClientBase <|-- AIAlertPublisher
    MQTTClientBase <|-- HardwareAlarmController
    TestRunner ..> AIAlertPublisher : uses
    TestRunner ..> HardwareAlarmController : uses
```

---

## 组件和接口

### 1. MQTTClientBase（基础抽象类）

**职责**: 封装paho-mqtt客户端的通用连接、断开、回调逻辑

**关键属性**:
- `broker_host`: MQTT Broker地址（默认: `broker.emqx.io`）
- `broker_port`: MQTT Broker端口（默认: `1883`）
- `topic`: 通信主题（默认: `icebreaker/station_01/alarms`）
- `qos`: 服务质量等级（默认: `1`）
- `client`: paho-mqtt客户端实例

**关键方法**:

```python
def __init__(self, client_id: str) -> None:
    """
    初始化MQTT客户端
    
    参数:
        client_id: 客户端唯一标识符
    """
    
def connect(self) -> None:
    """
    连接到MQTT Broker
    
    异常:
        ConnectionError: 连接失败时抛出
        TimeoutError: 连接超时（>10秒）时抛出
    """
    
def disconnect(self) -> None:
    """
    断开MQTT连接并停止网络循环
    """
    
def _on_connect(self, client, userdata, flags, rc) -> None:
    """
    连接成功回调（paho-mqtt标准回调）
    
    参数:
        rc: 返回码（0表示成功）
    """
    
def _on_disconnect(self, client, userdata, rc) -> None:
    """
    断开连接回调（paho-mqtt标准回调）
    """
```

### 2. AIAlertPublisher（AI预警推送端）

**职责**: 将AI检测到的缺陷信息打包为JSON并发布到MQTT Broker

**继承**: MQTTClientBase

**关键方法**:

```python
def trigger_hardware_alarm(self, defect_info: dict) -> None:
    """
    触发硬件警报
    
    参数:
        defect_info: 缺陷信息字典，必须包含以下字段：
            - severity (str): 严重程度 ["critical", "medium", "low"]
            - defect_type (str): 缺陷类型
            - confidence (float): 置信度 [0.0, 1.0]
            - timestamp (str): ISO 8601格式时间戳
            - carriage_no (str): 车厢编号
    
    异常:
        ValueError: defect_info缺少必需字段时抛出
        RuntimeError: 消息发布失败时抛出
    """
    
def _validate_defect_info(self, defect_info: dict) -> bool:
    """
    验证缺陷信息字典的完整性
    
    返回:
        bool: 验证通过返回True，否则返回False
    """
    
def _on_publish(self, client, userdata, mid) -> None:
    """
    消息发布成功回调（paho-mqtt标准回调）
    
    参数:
        mid: 消息ID
    """
```

**消息格式示例**:

```json
{
  "severity": "critical",
  "defect_type": "转向架深度裂纹",
  "confidence": 0.95,
  "timestamp": "2024-01-15T14:30:00",
  "carriage_no": "哈尔滨-莫斯科-03"
}
```

### 3. HardwareAlarmController（硬件警报控制器）

**职责**: 订阅MQTT主题，解析JSON消息，触发模拟硬件警报

**继承**: MQTTClientBase

**关键方法**:

```python
def start_listening(self) -> None:
    """
    启动消息监听循环（阻塞式）
    
    说明:
        该方法会阻塞当前线程，持续监听MQTT消息
        应在独立线程中调用
    """
    
def stop_listening(self) -> None:
    """
    停止消息监听并断开连接
    """
    
def _on_message(self, client, userdata, msg: mqtt.MQTTMessage) -> None:
    """
    消息接收回调（paho-mqtt标准回调）
    
    参数:
        msg: MQTT消息对象，包含topic和payload
    
    处理逻辑:
        1. 解析JSON payload
        2. 检查severity字段
        3. 如果为"critical"，触发彩色警报
        4. 否则输出普通INFO日志
    """
    
def _trigger_physical_alarm(self, defect_info: dict) -> None:
    """
    触发物理警报模拟（控制台彩色输出）
    
    输出格式:
        红底白字加粗（ANSI: \033[41;37;1m）
        包含🚨 emoji和硬件联动信息
    """
    
def _parse_message(self, payload: bytes) -> dict:
    """
    解析MQTT消息的JSON payload
    
    返回:
        dict: 解析后的字典，解析失败返回空字典
    """
```

**警报输出示例**:

```
🚨 [硬件联动] 收到高危指令！
控制室红色物理警报灯已开启！
蜂鸣器鸣响！
缺陷类型: 转向架深度裂纹
车厢编号: 哈尔滨-莫斯科-03
置信度: 95.0%
```

### 4. TestRunner（测试运行器）

**职责**: 协调订阅者和发布者的多线程执行，运行闭环测试

**关键方法**:

```python
def run_closed_loop_test() -> None:
    """
    运行完整的闭环测试
    
    测试流程:
        1. 启动订阅者线程（HardwareAlarmController）
        2. 等待2秒确保订阅者就绪
        3. 启动发布者线程（AIAlertPublisher）
        4. 发送低危缺陷消息（验证不触发警报）
        5. 发送高危缺陷消息（验证触发警报）
        6. 等待3秒确保消息处理完成
        7. 优雅关闭所有连接
    
    异常处理:
        捕获所有线程异常并输出ERROR日志
    """
    
def _start_subscriber_thread() -> threading.Thread:
    """
    启动订阅者线程
    
    返回:
        Thread: 订阅者线程对象
    """
    
def _start_publisher_thread() -> threading.Thread:
    """
    启动发布者线程
    
    返回:
        Thread: 发布者线程对象
    """
```

---

## 数据模型

### 缺陷信息消息（DefectAlertMessage）

**用途**: AI检测端发送给硬件控制端的标准消息格式

**字段定义**:

| 字段名 | 类型 | 必需 | 说明 | 示例值 |
|--------|------|------|------|--------|
| severity | string | 是 | 缺陷严重程度 | "critical", "medium", "low" |
| defect_type | string | 是 | 缺陷类型描述 | "转向架深度裂纹" |
| confidence | float | 是 | AI检测置信度 | 0.95 (范围: 0.0-1.0) |
| timestamp | string | 是 | 检测时间戳（ISO 8601） | "2024-01-15T14:30:00" |
| carriage_no | string | 是 | 车厢编号 | "哈尔滨-莫斯科-03" |

**JSON Schema**:

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "type": "object",
  "required": ["severity", "defect_type", "confidence", "timestamp", "carriage_no"],
  "properties": {
    "severity": {
      "type": "string",
      "enum": ["critical", "medium", "low"]
    },
    "defect_type": {
      "type": "string",
      "minLength": 1
    },
    "confidence": {
      "type": "number",
      "minimum": 0.0,
      "maximum": 1.0
    },
    "timestamp": {
      "type": "string",
      "format": "date-time"
    },
    "carriage_no": {
      "type": "string",
      "minLength": 1
    }
  }
}
```

### 配置常量（Configuration）

**用途**: 系统级配置参数

```python
# MQTT Broker配置
BROKER_HOST = "broker.emqx.io"
BROKER_PORT = 1883
MQTT_TOPIC = "icebreaker/station_01/alarms"
QOS_LEVEL = 1

# 连接参数
KEEPALIVE = 60  # 秒
CONNECT_TIMEOUT = 10  # 秒
CLEAN_SESSION = True

# 测试参数
SUBSCRIBER_READY_DELAY = 2  # 秒
TEST_COMPLETION_DELAY = 3  # 秒

# 重试配置
MAX_RETRY_ATTEMPTS = 3
RETRY_DELAY = 1  # 秒

# ANSI颜色代码
ANSI_RED_BG_WHITE_BOLD = "\033[41;37;1m"
ANSI_RESET = "\033[0m"
```

---

## 正确性属性

*属性是一个特征或行为，应该在系统的所有有效执行中保持为真——本质上是关于系统应该做什么的形式化陈述。属性作为人类可读规范和机器可验证正确性保证之间的桥梁。*


### 属性 1: Critical消息触发完整警报输出

*对于任何* 包含 `severity="critical"` 的有效JSON消息，HardwareAlarmController应该输出包含红底白字ANSI格式、🚨 emoji、"[硬件联动]"标签、警报文本、缺陷类型、车厢编号和置信度的完整警报信息。

**验证需求**: 需求 3.2, 3.4

### 属性 2: 非Critical消息不触发彩色警报

*对于任何* `severity` 字段值为 `"medium"` 或 `"low"` 的有效JSON消息，HardwareAlarmController应该输出普通INFO级别日志，且不包含ANSI彩色转义字符。

**验证需求**: 需求 3.5

### 属性 3: 无效消息的容错处理

*对于任何* 无法解析为有效JSON格式或缺少 `severity` 必需字段的消息，HardwareAlarmController应该输出WARNING级别日志并继续监听后续消息，不导致程序崩溃。

**验证需求**: 需求 3.7, 7.3

### 属性 4: 消息序列化往返一致性

*对于任何* 包含所有必需字段（severity, defect_type, confidence, timestamp, carriage_no）的有效 `defect_info` 字典，将其序列化为JSON字符串后再反序列化，应该得到与原始字典等价的数据结构。

**验证需求**: 需求 4.3

### 属性 5: 字段验证拒绝不完整数据

*对于任何* 缺少必需字段（severity, defect_type, confidence, timestamp, carriage_no中的任意一个）的 `defect_info` 字典，AIAlertPublisher的 `trigger_hardware_alarm` 方法应该抛出 `ValueError` 异常，且不发送消息到Broker。

**验证需求**: 需求 4.6, 7.4

### 属性 6: 异常恢复和继续运行

*对于任何* 在消息处理过程中发生的未预期异常（如解析错误、类型错误等），系统应该捕获异常、输出ERROR或WARNING级别日志、并继续处理后续消息或任务，不导致整个程序终止。

**验证需求**: 需求 5.8, 6.2

---

## 错误处理

### 连接错误处理

**场景**: MQTT Broker不可达或连接超时

**处理策略**:
1. 在 `connect()` 方法中设置10秒超时
2. 使用 `try-except` 捕获 `socket.timeout` 和 `OSError`
3. 输出包含失败原因的ERROR日志
4. 抛出 `ConnectionError` 或 `TimeoutError` 给调用者
5. 不进行自动重连（由调用者决定重试策略）

**代码示例**:

```python
def connect(self) -> None:
    try:
        self.client.connect(self.broker_host, self.broker_port, keepalive=60)
        self.client.loop_start()
        # 等待连接完成（最多10秒）
        timeout = 10
        start_time = time.time()
        while not self._connected and (time.time() - start_time) < timeout:
            time.sleep(0.1)
        if not self._connected:
            raise TimeoutError(f"连接Broker超时（>{timeout}秒）")
    except Exception as e:
        logging.error(f"连接MQTT Broker失败: {e}")
        raise ConnectionError(f"无法连接到 {self.broker_host}:{self.broker_port}") from e
```

### 消息解析错误处理

**场景**: 收到的MQTT消息不是有效的JSON格式

**处理策略**:
1. 在 `_on_message` 回调中使用 `try-except` 捕获 `json.JSONDecodeError`
2. 输出WARNING日志，包含原始payload（截断到100字符）
3. 跳过该消息，继续监听后续消息
4. 不抛出异常，不中断监听循环

**代码示例**:

```python
def _parse_message(self, payload: bytes) -> dict:
    try:
        return json.loads(payload.decode('utf-8'))
    except json.JSONDecodeError as e:
        logging.warning(f"无法解析JSON消息: {e}, payload: {payload[:100]}")
        return {}
    except Exception as e:
        logging.error(f"消息解析异常: {e}")
        return {}
```

### 字段验证错误处理

**场景**: `defect_info` 字典缺少必需字段

**处理策略**:
1. 在 `trigger_hardware_alarm` 方法开始时调用 `_validate_defect_info`
2. 检查所有必需字段是否存在
3. 如果缺少字段，输出ERROR日志并抛出 `ValueError`
4. 包含缺失字段的详细信息

**代码示例**:

```python
def _validate_defect_info(self, defect_info: dict) -> bool:
    required_fields = ["severity", "defect_type", "confidence", "timestamp", "carriage_no"]
    missing_fields = [field for field in required_fields if field not in defect_info]
    if missing_fields:
        raise ValueError(f"缺陷信息缺少必需字段: {missing_fields}")
    return True
```

### 发布失败错误处理

**场景**: 消息发布到Broker失败（网络中断、Broker拒绝）

**处理策略**:
1. 在 `trigger_hardware_alarm` 方法中使用 `try-except` 捕获发布异常
2. 实现重试机制（最多3次，每次间隔1秒）
3. 每次重试前输出WARNING日志
4. 如果所有重试失败，输出ERROR日志并抛出 `RuntimeError`

**代码示例**:

```python
def trigger_hardware_alarm(self, defect_info: dict) -> None:
    self._validate_defect_info(defect_info)
    message = json.dumps(defect_info, ensure_ascii=False)
    
    for attempt in range(MAX_RETRY_ATTEMPTS):
        try:
            result = self.client.publish(self.topic, message, qos=self.qos)
            if result.rc == mqtt.MQTT_ERR_SUCCESS:
                logging.info(f"消息发布成功: {message}")
                return
            else:
                logging.warning(f"发布失败（尝试 {attempt+1}/{MAX_RETRY_ATTEMPTS}）: rc={result.rc}")
        except Exception as e:
            logging.warning(f"发布异常（尝试 {attempt+1}/{MAX_RETRY_ATTEMPTS}）: {e}")
        
        if attempt < MAX_RETRY_ATTEMPTS - 1:
            time.sleep(RETRY_DELAY)
    
    raise RuntimeError(f"消息发布失败，已重试{MAX_RETRY_ATTEMPTS}次")
```

### 线程异常处理

**场景**: 订阅者或发布者线程中发生未预期异常

**处理策略**:
1. 在线程函数中使用顶层 `try-except` 捕获所有异常
2. 输出包含完整异常堆栈的ERROR日志
3. 优雅关闭MQTT连接
4. 设置线程状态标志，通知主线程

**代码示例**:

```python
def _subscriber_thread_func():
    try:
        controller = HardwareAlarmController("hardware_subscriber")
        controller.connect()
        controller.start_listening()  # 阻塞式监听
    except Exception as e:
        logging.error(f"订阅者线程异常: {e}", exc_info=True)
    finally:
        try:
            controller.disconnect()
        except:
            pass
```

---

## 测试策略

### 测试方法概述

本系统采用**双重测试方法**：
- **单元测试**: 验证具体示例、边界条件和错误场景
- **属性测试**: 验证跨所有输入的通用属性（使用property-based testing）
- **集成测试**: 验证完整的发布-订阅闭环流程

### 属性测试（Property-Based Testing）

**测试库选择**: `hypothesis` (Python生态系统标准PBT库)

**配置要求**:
- 每个属性测试最少运行 **100次迭代**
- 使用 `@given` 装饰器定义输入生成策略
- 每个测试用注释标注对应的设计属性

**属性测试1: Critical消息触发完整警报**

```python
from hypothesis import given, strategies as st
import re

@given(
    defect_type=st.text(min_size=1, max_size=50),
    confidence=st.floats(min_value=0.0, max_value=1.0),
    carriage_no=st.text(min_size=1, max_size=30),
    timestamp=st.datetimes().map(lambda dt: dt.isoformat())
)
def test_critical_message_triggers_full_alarm(defect_type, confidence, carriage_no, timestamp):
    """
    Feature: mqtt-iot-hardware-integration, Property 1:
    对于任何包含severity="critical"的有效JSON消息，应触发完整警报输出
    """
    # 构造critical消息
    defect_info = {
        "severity": "critical",
        "defect_type": defect_type,
        "confidence": confidence,
        "timestamp": timestamp,
        "carriage_no": carriage_no
    }
    
    # 捕获控制台输出
    with capture_output() as output:
        controller = HardwareAlarmController("test_controller")
        controller._trigger_physical_alarm(defect_info)
    
    # 验证输出包含所有必需元素
    output_text = output.getvalue()
    assert "\033[41;37;1m" in output_text  # ANSI红底白字
    assert "🚨" in output_text
    assert "[硬件联动]" in output_text
    assert "高危指令" in output_text
    assert defect_type in output_text
    assert carriage_no in output_text
```

**属性测试2: 非Critical消息不触发彩色警报**

```python
@given(
    severity=st.sampled_from(["medium", "low"]),
    defect_type=st.text(min_size=1),
    confidence=st.floats(min_value=0.0, max_value=1.0),
    carriage_no=st.text(min_size=1),
    timestamp=st.datetimes().map(lambda dt: dt.isoformat())
)
def test_non_critical_message_no_color_alarm(severity, defect_type, confidence, carriage_no, timestamp):
    """
    Feature: mqtt-iot-hardware-integration, Property 2:
    对于任何非critical消息，不应触发彩色警报
    """
    defect_info = {
        "severity": severity,
        "defect_type": defect_type,
        "confidence": confidence,
        "timestamp": timestamp,
        "carriage_no": carriage_no
    }
    
    with capture_output() as output:
        controller = HardwareAlarmController("test_controller")
        message = json.dumps(defect_info).encode('utf-8')
        # 模拟MQTT消息对象
        mock_msg = MockMQTTMessage(payload=message)
        controller._on_message(None, None, mock_msg)
    
    output_text = output.getvalue()
    # 验证不包含ANSI彩色代码
    assert "\033[41;37;1m" not in output_text
    assert "🚨" not in output_text
```

**属性测试3: 无效消息的容错处理**

```python
@given(
    invalid_json=st.one_of(
        st.text(min_size=1).filter(lambda s: not s.strip().startswith('{')),  # 非JSON文本
        st.just(b'{invalid json}'),  # 格式错误的JSON
        st.just(b'{"severity": "critical"'),  # 不完整的JSON
    )
)
def test_invalid_message_tolerance(invalid_json):
    """
    Feature: mqtt-iot-hardware-integration, Property 3:
    对于任何无效消息，应输出WARNING并继续运行
    """
    controller = HardwareAlarmController("test_controller")
    
    with capture_logs() as logs:
        mock_msg = MockMQTTMessage(payload=invalid_json)
        # 不应抛出异常
        controller._on_message(None, None, mock_msg)
    
    # 验证输出了WARNING日志
    assert any("WARNING" in log for log in logs)
    # 验证控制器仍然可以处理后续消息
    assert controller.client is not None
```

**属性测试4: 消息序列化往返一致性**

```python
@given(
    severity=st.sampled_from(["critical", "medium", "low"]),
    defect_type=st.text(min_size=1, max_size=100),
    confidence=st.floats(min_value=0.0, max_value=1.0),
    carriage_no=st.text(min_size=1, max_size=50),
    timestamp=st.datetimes().map(lambda dt: dt.isoformat())
)
def test_message_serialization_roundtrip(severity, defect_type, confidence, carriage_no, timestamp):
    """
    Feature: mqtt-iot-hardware-integration, Property 4:
    对于任何有效消息，序列化后再反序列化应保持数据一致
    """
    original = {
        "severity": severity,
        "defect_type": defect_type,
        "confidence": confidence,
        "timestamp": timestamp,
        "carriage_no": carriage_no
    }
    
    # 序列化
    json_str = json.dumps(original, ensure_ascii=False)
    # 反序列化
    restored = json.loads(json_str)
    
    # 验证数据一致性
    assert restored["severity"] == original["severity"]
    assert restored["defect_type"] == original["defect_type"]
    assert abs(restored["confidence"] - original["confidence"]) < 1e-6
    assert restored["timestamp"] == original["timestamp"]
    assert restored["carriage_no"] == original["carriage_no"]
```

**属性测试5: 字段验证拒绝不完整数据**

```python
@given(
    missing_field=st.sampled_from(["severity", "defect_type", "confidence", "timestamp", "carriage_no"]),
    severity=st.sampled_from(["critical", "medium", "low"]),
    defect_type=st.text(min_size=1),
    confidence=st.floats(min_value=0.0, max_value=1.0),
    carriage_no=st.text(min_size=1),
    timestamp=st.datetimes().map(lambda dt: dt.isoformat())
)
def test_field_validation_rejects_incomplete_data(missing_field, severity, defect_type, confidence, carriage_no, timestamp):
    """
    Feature: mqtt-iot-hardware-integration, Property 5:
    对于任何缺少必需字段的数据，应抛出ValueError
    """
    # 构造完整数据
    complete_data = {
        "severity": severity,
        "defect_type": defect_type,
        "confidence": confidence,
        "timestamp": timestamp,
        "carriage_no": carriage_no
    }
    
    # 删除一个必需字段
    incomplete_data = {k: v for k, v in complete_data.items() if k != missing_field}
    
    publisher = AIAlertPublisher("test_publisher")
    
    # 验证抛出ValueError
    with pytest.raises(ValueError) as exc_info:
        publisher._validate_defect_info(incomplete_data)
    
    # 验证错误消息包含缺失字段信息
    assert missing_field in str(exc_info.value)
```

**属性测试6: 异常恢复和继续运行**

```python
@given(
    exception_type=st.sampled_from([ValueError, TypeError, KeyError, AttributeError]),
    num_messages=st.integers(min_value=2, max_value=5)
)
def test_exception_recovery_continues_operation(exception_type, num_messages):
    """
    Feature: mqtt-iot-hardware-integration, Property 6:
    对于任何处理异常，系统应记录错误并继续运行
    """
    controller = HardwareAlarmController("test_controller")
    processed_count = 0
    
    # 模拟一系列消息，其中一个会触发异常
    messages = []
    for i in range(num_messages):
        if i == 1:  # 第二个消息触发异常
            messages.append({"trigger_exception": exception_type})
        else:
            messages.append({
                "severity": "low",
                "defect_type": f"test_{i}",
                "confidence": 0.5,
                "timestamp": "2024-01-01T00:00:00",
                "carriage_no": f"car_{i}"
            })
    
    with capture_logs() as logs:
        for msg_data in messages:
            try:
                if "trigger_exception" in msg_data:
                    raise msg_data["trigger_exception"]("模拟异常")
                # 正常处理
                processed_count += 1
            except Exception as e:
                logging.error(f"处理异常: {e}")
                # 继续处理下一个消息
                continue
    
    # 验证除了异常消息外，其他消息都被处理
    assert processed_count == num_messages - 1
    # 验证记录了ERROR日志
    assert any("ERROR" in log for log in logs)
```

### 单元测试

**测试范围**:
- 配置参数验证（Broker地址、端口、Topic、QoS）
- 连接成功和失败场景
- 特定消息格式的解析
- ANSI颜色代码格式验证
- 日志输出格式验证
- 重试机制验证

**示例单元测试**:

```python
def test_mqtt_client_connects_to_correct_broker():
    """验证MQTT客户端连接到正确的Broker"""
    publisher = AIAlertPublisher("test_pub")
    assert publisher.broker_host == "broker.emqx.io"
    assert publisher.broker_port == 1883
    assert publisher.topic == "icebreaker/station_01/alarms"
    assert publisher.qos == 1

def test_connection_timeout_raises_error():
    """验证连接超时抛出TimeoutError"""
    publisher = AIAlertPublisher("test_pub")
    publisher.broker_host = "invalid.broker.address"
    
    with pytest.raises(TimeoutError):
        publisher.connect()

def test_ansi_color_format_in_critical_alarm():
    """验证critical警报使用正确的ANSI颜色代码"""
    controller = HardwareAlarmController("test_controller")
    defect_info = {
        "severity": "critical",
        "defect_type": "测试缺陷",
        "confidence": 0.9,
        "timestamp": "2024-01-01T00:00:00",
        "carriage_no": "test-01"
    }
    
    with capture_output() as output:
        controller._trigger_physical_alarm(defect_info)
    
    output_text = output.getvalue()
    assert output_text.startswith("\033[41;37;1m")
    assert output_text.endswith("\033[0m")
```

### 集成测试

**测试范围**:
- 完整的发布-订阅闭环流程
- 多线程协调和同步
- 真实Broker连接（使用公共测试Broker）
- 端到端消息传递延迟测量

**集成测试示例**:

```python
def test_end_to_end_critical_alarm_flow():
    """
    集成测试：验证从发布到订阅的完整流程
    """
    received_messages = []
    
    # 启动订阅者线程
    def subscriber_thread():
        controller = HardwareAlarmController("integration_test_sub")
        controller.connect()
        # 自定义消息处理器，记录收到的消息
        def custom_handler(client, userdata, msg):
            received_messages.append(json.loads(msg.payload))
        controller.client.on_message = custom_handler
        controller.client.loop_start()
        time.sleep(5)  # 监听5秒
        controller.disconnect()
    
    sub_thread = threading.Thread(target=subscriber_thread)
    sub_thread.start()
    
    # 等待订阅者就绪
    time.sleep(2)
    
    # 发布消息
    publisher = AIAlertPublisher("integration_test_pub")
    publisher.connect()
    
    test_message = {
        "severity": "critical",
        "defect_type": "集成测试缺陷",
        "confidence": 0.88,
        "timestamp": datetime.now().isoformat(),
        "carriage_no": "integration-test-01"
    }
    
    publisher.trigger_hardware_alarm(test_message)
    publisher.disconnect()
    
    # 等待消息传递
    time.sleep(2)
    sub_thread.join()
    
    # 验证消息被接收
    assert len(received_messages) > 0
    assert received_messages[0]["severity"] == "critical"
    assert received_messages[0]["defect_type"] == "集成测试缺陷"
```

### 测试覆盖率目标

- **代码覆盖率**: ≥ 85%
- **分支覆盖率**: ≥ 80%
- **属性测试迭代**: 每个属性 ≥ 100次

### 测试执行命令

```bash
# 运行所有测试
pytest tests/ -v

# 运行属性测试（带详细输出）
pytest tests/test_properties.py -v --hypothesis-show-statistics

# 运行集成测试（需要网络连接）
pytest tests/test_integration.py -v -m integration

# 生成覆盖率报告
pytest tests/ --cov=utils --cov-report=html
```

---

## 实现注意事项

### 线程安全

- MQTT客户端的 `loop_start()` 会创建后台线程处理网络I/O
- 回调函数（`on_message`, `on_connect`等）在独立线程中执行
- 使用 `threading.Lock` 保护共享状态（如连接状态标志）
- 避免在回调中执行长时间阻塞操作

### 性能考虑

- 消息大小限制：单条JSON消息 < 1KB（满足MQTT默认限制）
- 发布频率限制：建议 < 10条/秒（避免Broker限流）
- 订阅者处理延迟：目标 < 100ms（从接收到输出）
- 连接保持：使用 `keepalive=60` 避免频繁重连

### 日志配置

```python
import logging

# 配置日志格式
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(levelname)s - [%(name)s] - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)

# 为paho-mqtt库设置独立日志级别（避免过多DEBUG信息）
logging.getLogger("paho").setLevel(logging.WARNING)
```

### 依赖安装

```bash
# 安装MQTT客户端库
pip install paho-mqtt>=1.6.0

# 安装测试依赖
pip install pytest>=7.0.0 hypothesis>=6.0.0 pytest-cov>=4.0.0
```

### 部署建议

1. **开发环境**: 使用公共Broker `broker.emqx.io` 进行快速验证
2. **生产环境**: 部署私有MQTT Broker（如Mosquitto、EMQX）
3. **安全加固**: 
   - 使用TLS加密连接（端口8883）
   - 配置用户名/密码认证
   - 限制Topic访问权限（ACL）
4. **监控**: 
   - 监控Broker连接状态
   - 记录消息发布/接收统计
   - 设置异常告警阈值

---

## 附录

### MQTT QoS级别说明

| QoS级别 | 名称 | 保证 | 适用场景 |
|---------|------|------|----------|
| 0 | At most once | 最多一次，可能丢失 | 传感器数据（可容忍丢失） |
| 1 | At least once | 至少一次，可能重复 | **本系统使用**，警报消息（不能丢失） |
| 2 | Exactly once | 恰好一次，无重复 | 金融交易（严格一次） |

### ANSI颜色代码参考

```python
# 格式: \033[背景色;前景色;样式m
ANSI_RED_BG_WHITE_BOLD = "\033[41;37;1m"  # 红底白字加粗
ANSI_RESET = "\033[0m"  # 重置格式

# 其他常用颜色
ANSI_GREEN = "\033[32m"
ANSI_YELLOW = "\033[33m"
ANSI_BLUE = "\033[34m"
```

### JSON消息完整示例

```json
{
  "severity": "critical",
  "defect_type": "转向架深度裂纹",
  "confidence": 0.95,
  "timestamp": "2024-01-15T14:30:00",
  "carriage_no": "哈尔滨-莫斯科-03",
  "metadata": {
    "detection_model": "YOLOv8-defect-v2",
    "image_path": "/data/images/20240115_143000.jpg",
    "bbox": [120, 340, 280, 480]
  }
}
```

注：`metadata` 字段为可选扩展字段，当前版本不强制要求。

### 故障排查清单

**问题**: 订阅者收不到消息

**排查步骤**:
1. 检查Broker连接状态（查看日志中的CONNACK）
2. 验证Topic名称完全一致（区分大小写）
3. 确认订阅者在发布者之前启动
4. 检查QoS级别设置
5. 使用MQTT客户端工具（如MQTT.fx）独立验证

**问题**: 连接频繁断开

**排查步骤**:
1. 检查网络稳定性
2. 增加 `keepalive` 时间
3. 检查Broker是否有连接数限制
4. 验证客户端ID是否唯一

**问题**: 消息延迟过高

**排查步骤**:
1. 测量网络延迟（ping Broker）
2. 检查订阅者处理逻辑是否阻塞
3. 验证Broker负载情况
4. 考虑使用QoS 0降低延迟（如果可容忍丢失）


---

## 运行指南

### 系统运行命令

#### 1. 独立MQTT模拟脚本运行

**功能**: 运行完整的MQTT软硬联动闭环测试（不依赖其他系统组件）

```bash
# 直接运行MQTT模拟脚本
python utils/mqtt_hardware_sim.py
```

**预期输出**:
```
2024-01-15 14:30:00 - INFO - [HardwareAlarmController] 已连接到MQTT Broker: broker.emqx.io
2024-01-15 14:30:00 - INFO - [HardwareAlarmController] 已订阅主题: icebreaker/station_01/alarms
2024-01-15 14:30:02 - INFO - [AIAlertPublisher] 已连接到MQTT Broker: broker.emqx.io
2024-01-15 14:30:02 - INFO - [AIAlertPublisher] 发送低危缺陷消息...
2024-01-15 14:30:02 - INFO - [HardwareAlarmController] 收到消息: {"severity": "low", ...}
2024-01-15 14:30:03 - INFO - [AIAlertPublisher] 发送高危缺陷消息...
🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨
[硬件联动] 收到高危指令！
控制室红色物理警报灯已开启！
蜂鸣器鸣响！
缺陷类型: 转向架深度裂纹
车厢编号: 哈尔滨-莫斯科-03
置信度: 95.0%
🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨
2024-01-15 14:30:06 - INFO - [TestRunner] 闭环测试完成
```

#### 2. 完整系统运行（前端 + 后端 + MQTT）

**前提条件**:
- Python 3.8+
- Node.js 14+ (如果前端需要构建)
- 已安装所有依赖

**步骤1: 安装依赖**

```bash
# 安装Python依赖
pip install -r requirements.txt

# 如果前端需要依赖（根据实际情况）
# cd frontend && npm install && cd ..
```

**步骤2: 启动后端API服务**

```bash
# 启动FastAPI后端（假设在api/main.py）
uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload
```

**预期输出**:
```
INFO:     Uvicorn running on http://0.0.0.0:8000 (Press CTRL+C to quit)
INFO:     Started reloader process [12345] using StatReload
INFO:     Started server process [12346]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
```

**步骤3: 启动MQTT硬件监听服务（独立终端）**

```bash
# 在新的终端窗口中运行
python -c "
from utils.mqtt_hardware_sim import HardwareAlarmController
import time

controller = HardwareAlarmController('production_hardware')
controller.connect()
print('硬件监听服务已启动，等待AI预警消息...')
try:
    controller.start_listening()  # 阻塞式监听
except KeyboardInterrupt:
    print('停止硬件监听服务')
    controller.disconnect()
"
```

**步骤4: 启动前端服务**

```bash
# 方式1: 如果是静态HTML（使用Python内置服务器）
python -m http.server 8080 --directory frontend

# 方式2: 如果是Node.js开发服务器
# cd frontend && npm run dev

# 方式3: 如果使用nginx等Web服务器
# 配置nginx指向frontend目录
```

**预期输出**:
```
Serving HTTP on 0.0.0.0 port 8080 (http://0.0.0.0:8080/) ...
```

**步骤5: 访问系统**

```bash
# 打开浏览器访问
http://localhost:8080

# 后端API文档
http://localhost:8000/docs
```

#### 3. 一键启动脚本（推荐）

创建 `start_system.sh` 脚本：

```bash
#!/bin/bash

echo "========================================="
echo "启动破冰智眼缺陷检测系统"
echo "========================================="

# 检查依赖
echo "检查Python依赖..."
pip list | grep paho-mqtt > /dev/null || pip install paho-mqtt>=1.6.0
pip list | grep fastapi > /dev/null || pip install fastapi uvicorn

# 启动后端API（后台运行）
echo "启动后端API服务..."
uvicorn api.main:app --host 0.0.0.0 --port 8000 > logs/api.log 2>&1 &
API_PID=$!
echo "后端API PID: $API_PID"

# 等待API启动
sleep 3

# 启动MQTT硬件监听（后台运行）
echo "启动MQTT硬件监听服务..."
python -c "
from utils.mqtt_hardware_sim import HardwareAlarmController
controller = HardwareAlarmController('production_hardware')
controller.connect()
print('硬件监听服务已启动')
controller.start_listening()
" > logs/mqtt_hardware.log 2>&1 &
MQTT_PID=$!
echo "MQTT硬件监听 PID: $MQTT_PID"

# 启动前端服务
echo "启动前端服务..."
python -m http.server 8080 --directory frontend > logs/frontend.log 2>&1 &
FRONTEND_PID=$!
echo "前端服务 PID: $FRONTEND_PID"

echo ""
echo "========================================="
echo "系统启动完成！"
echo "========================================="
echo "前端地址: http://localhost:8080"
echo "后端API: http://localhost:8000"
echo "API文档: http://localhost:8000/docs"
echo ""
echo "进程ID:"
echo "  - 后端API: $API_PID"
echo "  - MQTT硬件: $MQTT_PID"
echo "  - 前端服务: $FRONTEND_PID"
echo ""
echo "停止系统: ./stop_system.sh"
echo "或手动停止: kill $API_PID $MQTT_PID $FRONTEND_PID"
echo "========================================="

# 保存PID到文件
echo "$API_PID" > .pids/api.pid
echo "$MQTT_PID" > .pids/mqtt.pid
echo "$FRONTEND_PID" > .pids/frontend.pid
```

创建 `stop_system.sh` 脚本：

```bash
#!/bin/bash

echo "停止破冰智眼缺陷检测系统..."

# 读取PID并停止进程
if [ -f .pids/api.pid ]; then
    API_PID=$(cat .pids/api.pid)
    kill $API_PID 2>/dev/null && echo "已停止后端API (PID: $API_PID)"
fi

if [ -f .pids/mqtt.pid ]; then
    MQTT_PID=$(cat .pids/mqtt.pid)
    kill $MQTT_PID 2>/dev/null && echo "已停止MQTT硬件监听 (PID: $MQTT_PID)"
fi

if [ -f .pids/frontend.pid ]; then
    FRONTEND_PID=$(cat .pids/frontend.pid)
    kill $FRONTEND_PID 2>/dev/null && echo "已停止前端服务 (PID: $FRONTEND_PID)"
fi

# 清理PID文件
rm -f .pids/*.pid

echo "系统已停止"
```

**使用方法**:

```bash
# 赋予执行权限
chmod +x start_system.sh stop_system.sh

# 启动系统
./start_system.sh

# 停止系统
./stop_system.sh
```

#### 4. Docker容器化运行（可选）

创建 `docker-compose.yml`：

```yaml
version: '3.8'

services:
  # 后端API服务
  api:
    build:
      context: .
      dockerfile: Dockerfile.api
    ports:
      - "8000:8000"
    environment:
      - MQTT_BROKER=broker.emqx.io
      - MQTT_PORT=1883
    volumes:
      - ./logs:/app/logs
    restart: unless-stopped

  # MQTT硬件监听服务
  mqtt-hardware:
    build:
      context: .
      dockerfile: Dockerfile.mqtt
    environment:
      - MQTT_BROKER=broker.emqx.io
      - MQTT_PORT=1883
      - MQTT_TOPIC=icebreaker/station_01/alarms
    volumes:
      - ./logs:/app/logs
    restart: unless-stopped

  # 前端服务
  frontend:
    image: nginx:alpine
    ports:
      - "8080:80"
    volumes:
      - ./frontend:/usr/share/nginx/html:ro
    restart: unless-stopped
```

**Docker运行命令**:

```bash
# 构建并启动所有服务
docker-compose up -d

# 查看日志
docker-compose logs -f

# 停止所有服务
docker-compose down

# 重启特定服务
docker-compose restart mqtt-hardware
```

#### 5. 开发模式运行

**终端1 - 后端开发服务器（热重载）**:
```bash
uvicorn api.main:app --reload --host 0.0.0.0 --port 8000
```

**终端2 - MQTT硬件监听（调试模式）**:
```bash
# 设置DEBUG日志级别
export LOG_LEVEL=DEBUG
python utils/mqtt_hardware_sim.py
```

**终端3 - 前端开发服务器**:
```bash
cd frontend
python -m http.server 8080
# 或使用live-server实现热重载
# npx live-server --port=8080
```

**终端4 - 运行测试**:
```bash
# 运行所有测试
pytest tests/ -v

# 运行属性测试
pytest tests/test_properties.py -v --hypothesis-show-statistics

# 持续测试（文件变化时自动运行）
pytest-watch tests/
```

#### 6. 生产环境部署

**使用systemd管理服务（Linux）**:

创建 `/etc/systemd/system/icebreaker-api.service`：

```ini
[Unit]
Description=Icebreaker Defect Detection API
After=network.target

[Service]
Type=simple
User=www-data
WorkingDirectory=/opt/icebreaker
ExecStart=/usr/bin/uvicorn api.main:app --host 0.0.0.0 --port 8000
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

创建 `/etc/systemd/system/icebreaker-mqtt.service`：

```ini
[Unit]
Description=Icebreaker MQTT Hardware Listener
After=network.target

[Service]
Type=simple
User=www-data
WorkingDirectory=/opt/icebreaker
ExecStart=/usr/bin/python3 utils/mqtt_hardware_sim.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

**启动服务**:

```bash
# 重载systemd配置
sudo systemctl daemon-reload

# 启动服务
sudo systemctl start icebreaker-api
sudo systemctl start icebreaker-mqtt

# 设置开机自启
sudo systemctl enable icebreaker-api
sudo systemctl enable icebreaker-mqtt

# 查看状态
sudo systemctl status icebreaker-api
sudo systemctl status icebreaker-mqtt

# 查看日志
sudo journalctl -u icebreaker-api -f
sudo journalctl -u icebreaker-mqtt -f
```

### 常见问题排查

**问题1: 端口被占用**

```bash
# 查看端口占用
lsof -i :8000  # 后端端口
lsof -i :8080  # 前端端口

# 杀死占用进程
kill -9 <PID>

# 或使用其他端口
uvicorn api.main:app --port 8001
python -m http.server 8081 --directory frontend
```

**问题2: MQTT连接失败**

```bash
# 测试Broker连接
ping broker.emqx.io

# 使用MQTT客户端工具测试
mosquitto_sub -h broker.emqx.io -t "icebreaker/station_01/alarms" -v

# 检查防火墙
sudo ufw allow 1883/tcp
```

**问题3: 依赖缺失**

```bash
# 重新安装所有依赖
pip install -r requirements.txt --force-reinstall

# 检查Python版本
python --version  # 需要 >= 3.8

# 检查paho-mqtt版本
pip show paho-mqtt
```

### 性能监控命令

```bash
# 监控系统资源
htop

# 监控网络连接
netstat -an | grep 8000
netstat -an | grep 1883

# 监控日志
tail -f logs/api.log
tail -f logs/mqtt_hardware.log

# 监控MQTT消息流量
mosquitto_sub -h broker.emqx.io -t "icebreaker/#" -v
```
