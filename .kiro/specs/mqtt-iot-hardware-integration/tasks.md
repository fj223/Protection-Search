# 实现计划：MQTT物联网软硬联动系统

## 概述

本实现计划将MQTT物联网软硬联动系统的设计转化为可执行的编码任务。系统采用发布-订阅架构，通过MQTT协议实现AI检测端与硬件控制端的实时通信。实现将使用Python 3.x和paho-mqtt库，支持独立运行的闭环测试验证。

## 任务

- [ ] 1. 创建项目基础结构和配置
  - 创建 `utils/mqtt_hardware_sim.py` 脚本文件
  - 在脚本顶部添加依赖说明注释（paho-mqtt >= 1.6.0）
  - 配置Python日志系统（logging模块，包含时间戳、级别、模块名）
  - 定义系统常量（BROKER_HOST、BROKER_PORT、MQTT_TOPIC、QOS_LEVEL等）
  - 添加完整的模块文档字符串，说明系统功能和使用方法
  - _需求: 1.1, 1.4, 1.5, 2.1, 2.2, 2.3, 8.6, 9.1, 9.2, 10.2_

- [ ] 2. 实现MQTTClientBase基础抽象类
  - [ ] 2.1 实现基础类结构和初始化方法
    - 定义MQTTClientBase抽象类，包含broker_host、broker_port、topic、qos等属性
    - 实现 `__init__(client_id: str)` 方法，初始化paho-mqtt客户端实例
    - 添加连接状态标志（_connected）和线程锁保护
    - 添加详细的类文档字符串和类型提示
    - _需求: 2.1, 2.4, 8.1, 8.2_

  - [ ] 2.2 实现连接和断开方法
    - 实现 `connect()` 方法，连接到MQTT Broker并启动网络循环
    - 添加10秒连接超时检测，超时抛出TimeoutError
    - 实现 `disconnect()` 方法，优雅关闭连接和网络循环
    - 实现 `_on_connect()` 回调，处理连接成功事件并输出INFO日志
    - 实现 `_on_disconnect()` 回调，处理断开连接事件
    - 添加异常处理，捕获socket.timeout和OSError，输出ERROR日志
    - _需求: 2.2, 2.5, 2.6, 6.1, 6.4, 6.5, 9.5_

  - [ ]* 2.3 编写MQTTClientBase单元测试
    - 测试客户端初始化参数正确性（broker地址、端口、topic、qos）
    - 测试连接超时场景（使用无效broker地址）
    - 测试正常连接和断开流程
    - _需求: 2.2, 6.1_

- [ ] 3. 实现AIAlertPublisher发布者类
  - [ ] 3.1 实现发布者类结构和消息验证
    - 定义AIAlertPublisher类，继承MQTTClientBase
    - 实现 `_validate_defect_info(defect_info: dict)` 方法
    - 验证必需字段：severity、defect_type、confidence、timestamp、carriage_no
    - 缺少字段时抛出ValueError，包含缺失字段详细信息
    - 添加类型提示和文档字符串
    - _需求: 4.2, 4.6, 7.1, 7.4, 8.1, 8.2_

  - [ ] 3.2 实现消息发布方法
    - 实现 `trigger_hardware_alarm(defect_info: dict)` 方法
    - 调用_validate_defect_info验证输入数据
    - 将defect_info序列化为JSON字符串（ensure_ascii=False支持中文）
    - 发布消息到MQTT Broker，使用QoS 1
    - 实现重试机制（最多3次，每次间隔1秒）
    - 发布成功输出INFO日志，失败输出ERROR日志并抛出RuntimeError
    - 实现 `_on_publish()` 回调，记录消息发布成功事件
    - _需求: 4.1, 4.3, 4.4, 4.5, 4.7, 4.8, 6.3, 9.5_

  - [ ]* 3.3 编写AIAlertPublisher单元测试
    - 测试字段验证功能（缺少必需字段时抛出ValueError）
    - 测试消息序列化格式正确性
    - 测试发布失败重试机制
    - _需求: 4.6, 7.4_

- [ ] 4. 实现HardwareAlarmController订阅者类
  - [ ] 4.1 实现订阅者类结构和消息解析
    - 定义HardwareAlarmController类，继承MQTTClientBase
    - 实现 `_parse_message(payload: bytes)` 方法
    - 解析JSON payload，捕获json.JSONDecodeError
    - 解析失败输出WARNING日志并返回空字典
    - 添加类型提示和文档字符串
    - _需求: 3.1, 3.7, 6.2, 8.1, 8.2_

  - [ ] 4.2 实现消息监听和处理方法
    - 实现 `start_listening()` 方法，订阅topic并启动阻塞式消息循环
    - 实现 `stop_listening()` 方法，停止监听并断开连接
    - 实现 `_on_message()` 回调，处理接收到的MQTT消息
    - 调用_parse_message解析消息，检查severity字段
    - severity为"critical"时调用_trigger_physical_alarm
    - 非critical消息输出普通INFO日志
    - 消息处理完成后输出DEBUG日志（包含完整消息内容）
    - 订阅成功后输出包含topic名称的INFO日志
    - _需求: 3.1, 3.2, 3.5, 3.6, 3.8, 9.5, 9.6_

  - [ ] 4.3 实现物理警报触发方法
    - 实现 `_trigger_physical_alarm(defect_info: dict)` 方法
    - 使用ANSI转义字符输出红底白字加粗格式（\033[41;37;1m）
    - 输出内容包含：🚨 emoji、"[硬件联动]"标签、"收到高危指令！"
    - 输出"控制室红色物理警报灯已开启！"和"蜂鸣器鸣响！"
    - 输出缺陷类型、车厢编号、置信度（格式化为百分比）
    - 输出结束时重置ANSI格式（\033[0m）
    - _需求: 3.2, 3.3, 3.4_

  - [ ]* 4.4 编写HardwareAlarmController单元测试
    - 测试JSON消息解析功能（有效和无效JSON）
    - 测试critical消息触发彩色警报
    - 测试非critical消息不触发彩色警报
    - 测试ANSI颜色代码格式正确性
    - _需求: 3.2, 3.3, 3.5, 3.7_

- [ ] 5. 实现TestRunner测试运行器
  - [ ] 5.1 实现多线程测试协调逻辑
    - 定义TestRunner类或run_closed_loop_test函数
    - 实现 `_start_subscriber_thread()` 方法，创建并启动订阅者线程
    - 实现 `_start_publisher_thread()` 方法，创建并启动发布者线程
    - 订阅者线程：创建HardwareAlarmController实例，连接并启动监听
    - 发布者线程：等待2秒确保订阅者就绪，创建AIAlertPublisher实例
    - 添加顶层try-except捕获线程异常，输出ERROR日志和异常堆栈
    - _需求: 5.1, 5.2, 5.3, 5.8, 6.2_

  - [ ] 5.2 实现闭环测试场景
    - 实现 `run_closed_loop_test()` 方法
    - 场景1：发送低危缺陷消息（severity: "low"），验证不触发彩色警报
    - 场景2：发送高危缺陷消息（severity: "critical", defect_type: "转向架深度裂纹", confidence: 0.95）
    - 高危消息包含完整字段：timestamp（当前时间ISO格式）、carriage_no: "哈尔滨-莫斯科-03"
    - 等待3秒确保消息处理完成
    - 优雅关闭所有MQTT连接（调用disconnect和loop_stop）
    - 输出测试流程关键步骤信息（启动监听、发送消息、测试完成）
    - _需求: 5.3, 5.4, 5.5, 5.6, 5.7, 6.6_

  - [ ]* 5.3 编写集成测试
    - 测试完整的发布-订阅闭环流程
    - 验证消息从发布者传递到订阅者
    - 测量端到端消息传递延迟
    - _需求: 5.1, 5.2, 5.3, 5.4, 5.5_

- [ ] 6. 添加脚本入口和文档
  - 添加 `if __name__ == '__main__':` 入口防护
  - 在入口中调用run_closed_loop_test()执行闭环测试
  - 在脚本顶部添加完整的使用说明注释
  - 添加JSON消息格式示例注释
  - 添加依赖安装命令注释（pip install paho-mqtt>=1.6.0）
  - 确保所有类和方法都有详细的中文文档字符串
  - _需求: 1.2, 1.3, 1.4, 7.2, 8.2, 8.3, 10.1, 10.2_

- [ ] 7. 检查点 - 运行独立脚本测试
  - 运行 `python utils/mqtt_hardware_sim.py` 验证闭环测试
  - 确认订阅者成功连接并监听消息
  - 确认低危消息输出普通INFO日志
  - 确认高危消息触发红底白字彩色警报
  - 确认所有连接优雅关闭
  - 确保所有测试通过，如有问题请询问用户

- [ ]* 8. 编写属性测试（Property-Based Testing）
  - [ ]* 8.1 编写属性测试1：Critical消息触发完整警报
    - **属性1: Critical消息触发完整警报输出**
    - **验证需求: 3.2, 3.4**
    - 使用hypothesis库生成随机defect_type、confidence、carriage_no、timestamp
    - 构造severity="critical"的消息
    - 验证输出包含ANSI红底白字、🚨 emoji、"[硬件联动]"、警报文本、缺陷信息
    - 最少运行100次迭代

  - [ ]* 8.2 编写属性测试2：非Critical消息不触发彩色警报
    - **属性2: 非Critical消息不触发彩色警报**
    - **验证需求: 3.5**
    - 使用hypothesis生成severity为"medium"或"low"的消息
    - 验证输出不包含ANSI彩色代码和🚨 emoji
    - 最少运行100次迭代

  - [ ]* 8.3 编写属性测试3：无效消息的容错处理
    - **属性3: 无效消息的容错处理**
    - **验证需求: 3.7, 7.3**
    - 使用hypothesis生成无效JSON或缺少severity字段的消息
    - 验证输出WARNING日志且不导致程序崩溃
    - 验证控制器继续监听后续消息
    - 最少运行100次迭代

  - [ ]* 8.4 编写属性测试4：消息序列化往返一致性
    - **属性4: 消息序列化往返一致性**
    - **验证需求: 4.3**
    - 使用hypothesis生成包含所有必需字段的defect_info字典
    - 序列化为JSON后再反序列化
    - 验证数据一致性（所有字段值相等）
    - 最少运行100次迭代

  - [ ]* 8.5 编写属性测试5：字段验证拒绝不完整数据
    - **属性5: 字段验证拒绝不完整数据**
    - **验证需求: 4.6, 7.4**
    - 使用hypothesis生成缺少一个必需字段的defect_info字典
    - 验证trigger_hardware_alarm抛出ValueError
    - 验证错误消息包含缺失字段信息
    - 最少运行100次迭代

  - [ ]* 8.6 编写属性测试6：异常恢复和继续运行
    - **属性6: 异常恢复和继续运行**
    - **验证需求: 5.8, 6.2**
    - 使用hypothesis生成一系列消息，其中一个触发异常
    - 验证系统捕获异常并记录ERROR日志
    - 验证系统继续处理后续消息
    - 最少运行100次迭代

- [ ]* 9. 配置测试环境和运行测试
  - 安装测试依赖：pytest>=7.0.0、hypothesis>=6.0.0、pytest-cov>=4.0.0
  - 创建tests目录和测试文件结构
  - 运行所有单元测试：`pytest tests/ -v`
  - 运行属性测试：`pytest tests/test_properties.py -v --hypothesis-show-statistics`
  - 运行集成测试：`pytest tests/test_integration.py -v -m integration`
  - 生成覆盖率报告：`pytest tests/ --cov=utils --cov-report=html`
  - 确保代码覆盖率 ≥ 85%，分支覆盖率 ≥ 80%

- [ ] 10. 更新项目依赖文件
  - 在项目根目录的requirements.txt中添加paho-mqtt>=1.6.0
  - 添加可选测试依赖到requirements-dev.txt
  - 验证依赖安装：`pip install -r requirements.txt`
  - _需求: 10.1, 10.3, 10.4, 10.5_

- [ ] 11. 最终检查点 - 完整系统验证
  - 运行独立MQTT脚本，确认闭环测试成功
  - 确认所有日志输出格式正确（时间戳、级别、模块名）
  - 确认彩色警报输出格式符合要求
  - 确认异常处理机制工作正常
  - 确认代码符合PEP 8规范
  - 确保所有测试通过，如有问题请询问用户

## 注意事项

- 任务标记 `*` 的为可选任务，可跳过以加快MVP开发
- 每个任务都引用了具体的需求编号，确保可追溯性
- 检查点任务用于增量验证，确保每个阶段功能正常
- 属性测试验证通用正确性属性，单元测试验证具体示例和边界条件
- 所有代码必须包含详细的中文注释和文档字符串
- 使用Python类型提示提高代码可维护性
