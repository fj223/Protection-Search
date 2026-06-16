#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
《破冰智眼》MQTT物联网软硬联动系统
IceBreaker Train Defect Detection - MQTT IoT Hardware Integration System

功能说明：
    本模块实现AI预警系统与物理硬件设备的实时联动，通过工业级MQTT协议
    实现从AI检测到硬件响应的完整闭环控制。当检测到高危缺陷时，自动触发
    控制室的物理警报设备（警示灯、蜂鸣器）。

依赖要求：
    - paho-mqtt >= 1.6.0

安装命令：
    pip install paho-mqtt>=1.6.0

使用方法：
    # 方式1：直接运行脚本（执行闭环测试）
    python utils/mqtt_hardware_sim.py
    
    # 方式2：作为模块导入
    from utils.mqtt_hardware_sim import AIAlertPublisher, HardwareAlarmController
    
    # 启动硬件监听
    controller = HardwareAlarmController("hardware_01")
    controller.connect()
    controller.start_listening()
    
    # 发送警报
    publisher = AIAlertPublisher("ai_publisher_01")
    publisher.connect()
    publisher.trigger_hardware_alarm({
        "severity": "critical",
        "defect_type": "转向架深度裂纹",
        "confidence": 0.95,
        "timestamp": "2024-01-15T14:30:00",
        "carriage_no": "哈尔滨-莫斯科-03"
    })

JSON消息格式示例：
    {
        "severity": "critical",        # 严重程度: "critical", "medium", "low"
        "defect_type": "转向架深度裂纹",  # 缺陷类型描述
        "confidence": 0.95,            # AI检测置信度 [0.0, 1.0]
        "timestamp": "2024-01-15T14:30:00",  # ISO 8601格式时间戳
        "carriage_no": "哈尔滨-莫斯科-03"    # 车厢编号
    }

作者：破冰智眼团队
版本：1.0.0
日期：2024-01-15
"""

import json
import logging
import threading
import time
from datetime import datetime
from typing import Dict, Any, Optional

try:
    import paho.mqtt.client as mqtt
except ImportError as e:
    print("依赖库缺失：paho-mqtt")
    print("请运行以下命令安装依赖：")
    print("pip install paho-mqtt>=1.6.0")
    raise SystemExit(1) from e


# ==================== 系统配置常量 ====================

# MQTT Broker配置
BROKER_HOST = "broker.emqx.io"  # 免费公共MQTT Broker
BROKER_PORT = 1883              # 非加密连接端口
MQTT_TOPIC = "icebreaker/station_01/alarms"  # 通信主题
QOS_LEVEL = 1                   # 服务质量等级（至少一次传递）

# 连接参数
KEEPALIVE = 60                  # 心跳间隔（秒）
CONNECT_TIMEOUT = 10            # 连接超时（秒）
CLEAN_SESSION = True            # 清除旧会话状态

# 测试参数
SUBSCRIBER_READY_DELAY = 2      # 订阅者就绪等待时间（秒）
TEST_COMPLETION_DELAY = 3       # 测试完成等待时间（秒）

# 重试配置
MAX_RETRY_ATTEMPTS = 3          # 最大重试次数
RETRY_DELAY = 1                 # 重试间隔（秒）

# ANSI颜色代码（用于控制台彩色输出）
ANSI_RED_BG_WHITE_BOLD = "\033[41;37;1m"  # 红底白字加粗
ANSI_RESET = "\033[0m"                     # 重置格式


# ==================== 日志配置 ====================

# 配置日志格式：时间戳 - 级别 - [模块名] - 消息
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - [%(name)s] - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)

# 为paho-mqtt库设置独立日志级别（避免过多DEBUG信息）
logging.getLogger("paho").setLevel(logging.WARNING)


# ==================== MQTT客户端基础类 ====================

class MQTTClientBase:
    """
    MQTT客户端基础抽象类
    
    封装paho-mqtt客户端的通用连接、断开、回调逻辑，为发布者和订阅者
    提供统一的基础功能。
    
    属性:
        broker_host (str): MQTT Broker地址
        broker_port (int): MQTT Broker端口
        topic (str): 通信主题
        qos (int): 服务质量等级
        client (mqtt.Client): paho-mqtt客户端实例
        logger (logging.Logger): 日志记录器
    """
    
    def __init__(self, client_id: str) -> None:
        """
        初始化MQTT客户端
        
        参数:
            client_id: 客户端唯一标识符
        """
        self.broker_host = BROKER_HOST
        self.broker_port = BROKER_PORT
        self.topic = MQTT_TOPIC
        self.qos = QOS_LEVEL
        
        # 创建MQTT客户端实例
        self.client = mqtt.Client(client_id=client_id, clean_session=CLEAN_SESSION)
        
        # 设置回调函数
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        
        # 连接状态标志
        self._connected = False
        self._lock = threading.Lock()
        
        # 日志记录器
        self.logger = logging.getLogger(self.__class__.__name__)
    
    def connect(self) -> None:
        """
        连接到MQTT Broker
        
        异常:
            ConnectionError: 连接失败时抛出
            TimeoutError: 连接超时（>10秒）时抛出
        """
        try:
            self.logger.info(f"正在连接到MQTT Broker: {self.broker_host}:{self.broker_port}")
            
            # 连接到Broker
            self.client.connect(self.broker_host, self.broker_port, keepalive=KEEPALIVE)
            
            # 启动网络循环（后台线程处理网络I/O）
            self.client.loop_start()
            
            # 等待连接完成（最多10秒）
            start_time = time.time()
            while not self._connected and (time.time() - start_time) < CONNECT_TIMEOUT:
                time.sleep(0.1)
            
            if not self._connected:
                raise TimeoutError(f"连接Broker超时（>{CONNECT_TIMEOUT}秒）")
            
            self.logger.info(f"已成功连接到MQTT Broker: {self.broker_host}")
            
        except Exception as e:
            self.logger.error(f"连接MQTT Broker失败: {e}")
            raise ConnectionError(f"无法连接到 {self.broker_host}:{self.broker_port}") from e
    
    def disconnect(self) -> None:
        """
        断开MQTT连接并停止网络循环
        """
        try:
            self.client.loop_stop()
            self.client.disconnect()
            self.logger.info("已断开MQTT连接")
        except Exception as e:
            self.logger.warning(f"断开连接时发生异常: {e}")
    
    def _on_connect(self, client, userdata, flags, rc) -> None:
        """
        连接成功回调（paho-mqtt标准回调）
        
        参数:
            client: MQTT客户端实例
            userdata: 用户数据
            flags: 连接标志
            rc: 返回码（0表示成功）
        """
        if rc == 0:
            with self._lock:
                self._connected = True
            self.logger.info(f"MQTT连接成功，返回码: {rc}")
        else:
            self.logger.error(f"MQTT连接失败，返回码: {rc}")
    
    def _on_disconnect(self, client, userdata, rc) -> None:
        """
        断开连接回调（paho-mqtt标准回调）
        
        参数:
            client: MQTT客户端实例
            userdata: 用户数据
            rc: 返回码
        """
        with self._lock:
            self._connected = False
        
        if rc != 0:
            self.logger.warning(f"意外断开连接，返回码: {rc}")
        else:
            self.logger.info("正常断开连接")


# ==================== AI预警推送端（发布者） ====================

class AIAlertPublisher(MQTTClientBase):
    """
    AI预警推送端（MQTT发布者）
    
    模拟FastAPI后端，将AI检测到的缺陷数据打包为JSON并发布到MQTT Broker，
    触发硬件设备的联动响应。
    
    示例:
        publisher = AIAlertPublisher("ai_publisher_01")
        publisher.connect()
        
        defect_info = {
            "severity": "critical",
            "defect_type": "转向架深度裂纹",
            "confidence": 0.95,
            "timestamp": "2024-01-15T14:30:00",
            "carriage_no": "哈尔滨-莫斯科-03"
        }
        
        publisher.trigger_hardware_alarm(defect_info)
        publisher.disconnect()
    """
    
    def __init__(self, client_id: str) -> None:
        """
        初始化AI预警推送端
        
        参数:
            client_id: 客户端唯一标识符
        """
        super().__init__(client_id)
        
        # 设置发布回调
        self.client.on_publish = self._on_publish
    
    def trigger_hardware_alarm(self, defect_info: Dict[str, Any]) -> None:
        """
        触发硬件警报
        
        将缺陷信息打包为JSON并发布到MQTT Broker，触发硬件设备响应。
        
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
        # 验证输入数据
        self._validate_defect_info(defect_info)
        
        # 序列化为JSON字符串（ensure_ascii=False支持中文）
        message = json.dumps(defect_info, ensure_ascii=False)
        
        # 发布消息（带重试机制）
        for attempt in range(MAX_RETRY_ATTEMPTS):
            try:
                result = self.client.publish(self.topic, message, qos=self.qos)
                
                if result.rc == mqtt.MQTT_ERR_SUCCESS:
                    self.logger.info(f"消息发布成功: {message}")
                    return
                else:
                    self.logger.warning(
                        f"发布失败（尝试 {attempt + 1}/{MAX_RETRY_ATTEMPTS}）: rc={result.rc}"
                    )
            except Exception as e:
                self.logger.warning(
                    f"发布异常（尝试 {attempt + 1}/{MAX_RETRY_ATTEMPTS}）: {e}"
                )
            
            # 重试前等待
            if attempt < MAX_RETRY_ATTEMPTS - 1:
                time.sleep(RETRY_DELAY)
        
        # 所有重试失败
        raise RuntimeError(f"消息发布失败，已重试{MAX_RETRY_ATTEMPTS}次")
    
    def _validate_defect_info(self, defect_info: Dict[str, Any]) -> bool:
        """
        验证缺陷信息字典的完整性
        
        参数:
            defect_info: 缺陷信息字典
        
        返回:
            bool: 验证通过返回True
        
        异常:
            ValueError: 缺少必需字段时抛出
        """
        required_fields = ["severity", "defect_type", "confidence", "timestamp", "carriage_no"]
        missing_fields = [field for field in required_fields if field not in defect_info]
        
        if missing_fields:
            raise ValueError(f"缺陷信息缺少必需字段: {missing_fields}")
        
        return True
    
    def _on_publish(self, client, userdata, mid) -> None:
        """
        消息发布成功回调（paho-mqtt标准回调）
        
        参数:
            client: MQTT客户端实例
            userdata: 用户数据
            mid: 消息ID
        """
        self.logger.debug(f"消息发布确认，消息ID: {mid}")


# ==================== 硬件模拟终端（订阅者） ====================

class HardwareAlarmController(MQTTClientBase):
    """
    硬件警报控制器（MQTT订阅者）
    
    模拟控制室的物理警示灯和蜂鸣器，监听MQTT主题，当收到高危警报时
    在控制台输出醒目的彩色警报信息。
    
    示例:
        controller = HardwareAlarmController("hardware_01")
        controller.connect()
        controller.start_listening()  # 阻塞式监听
    """
    
    def __init__(self, client_id: str) -> None:
        """
        初始化硬件警报控制器
        
        参数:
            client_id: 客户端唯一标识符
        """
        super().__init__(client_id)
        
        # 设置消息接收回调
        self.client.on_message = self._on_message
    
    def start_listening(self) -> None:
        """
        启动消息监听循环（阻塞式）
        
        说明:
            该方法会阻塞当前线程，持续监听MQTT消息。
            应在独立线程中调用。
        """
        try:
            # 订阅主题
            self.client.subscribe(self.topic, qos=self.qos)
            self.logger.info(f"已订阅主题: {self.topic}")
            
            # 启动阻塞式消息循环
            self.client.loop_forever()
            
        except Exception as e:
            self.logger.error(f"消息监听异常: {e}", exc_info=True)
    
    def stop_listening(self) -> None:
        """
        停止消息监听并断开连接
        """
        self.disconnect()
    
    def _on_message(self, client, userdata, msg: mqtt.MQTTMessage) -> None:
        """
        消息接收回调（paho-mqtt标准回调）
        
        参数:
            client: MQTT客户端实例
            userdata: 用户数据
            msg: MQTT消息对象，包含topic和payload
        
        处理逻辑:
            1. 解析JSON payload
            2. 检查severity字段
            3. 如果为"critical"，触发彩色警报
            4. 否则输出普通INFO日志
        """
        try:
            # 解析JSON消息
            defect_info = self._parse_message(msg.payload)
            
            if not defect_info:
                return  # 解析失败，跳过
            
            # 检查severity字段
            severity = defect_info.get("severity", "")
            
            if severity == "critical":
                # 触发高危警报
                self._trigger_physical_alarm(defect_info)
            else:
                # 普通消息，输出INFO日志
                self.logger.info(
                    f"收到{severity}级别消息: "
                    f"{defect_info.get('defect_type', 'N/A')} - "
                    f"{defect_info.get('carriage_no', 'N/A')}"
                )
            
            # 输出DEBUG日志（完整消息内容）
            self.logger.debug(f"完整消息内容: {json.dumps(defect_info, ensure_ascii=False)}")
            
        except Exception as e:
            self.logger.error(f"消息处理异常: {e}", exc_info=True)
    
    def _trigger_physical_alarm(self, defect_info: Dict[str, Any]) -> None:
        """
        触发物理警报模拟（控制台彩色输出）
        
        使用ANSI转义字符输出红底白字加粗格式的警报信息，
        模拟真实物理设备（警示灯、蜂鸣器）的行为。
        
        参数:
            defect_info: 缺陷信息字典
        
        输出格式:
            🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨
            [硬件联动] 收到高危指令！
            控制室红色物理警报灯已开启！
            蜂鸣器鸣响！
            缺陷类型: 转向架深度裂纹
            车厢编号: 哈尔滨-莫斯科-03
            置信度: 95.0%
            🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨
        """
        # 提取缺陷信息
        defect_type = defect_info.get("defect_type", "未知缺陷")
        carriage_no = defect_info.get("carriage_no", "未知车厢")
        confidence = defect_info.get("confidence", 0.0)
        
        # 构造警报信息
        alarm_message = f"""
{ANSI_RED_BG_WHITE_BOLD}
{'🚨' * 20}
[硬件联动] 收到高危指令！
控制室红色物理警报灯已开启！
蜂鸣器鸣响！
缺陷类型: {defect_type}
车厢编号: {carriage_no}
置信度: {confidence * 100:.1f}%
{'🚨' * 20}
{ANSI_RESET}
"""
        
        # 输出彩色警报
        print(alarm_message)
        
        # 同时记录到日志
        self.logger.warning(
            f"触发高危警报 - 缺陷类型: {defect_type}, "
            f"车厢编号: {carriage_no}, 置信度: {confidence * 100:.1f}%"
        )
    
    def _parse_message(self, payload: bytes) -> Dict[str, Any]:
        """
        解析MQTT消息的JSON payload
        
        参数:
            payload: 消息负载（字节流）
        
        返回:
            dict: 解析后的字典，解析失败返回空字典
        """
        try:
            return json.loads(payload.decode('utf-8'))
        except json.JSONDecodeError as e:
            self.logger.warning(f"无法解析JSON消息: {e}, payload: {payload[:100]}")
            return {}
        except Exception as e:
            self.logger.error(f"消息解析异常: {e}")
            return {}


# ==================== 测试运行器 ====================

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
    logger = logging.getLogger("TestRunner")
    logger.info("=" * 60)
    logger.info("开始MQTT物联网软硬联动闭环测试")
    logger.info("=" * 60)
    
    # 全局变量，用于线程间通信
    controller = None
    publisher = None
    
    def subscriber_thread():
        """订阅者线程函数"""
        nonlocal controller
        try:
            controller = HardwareAlarmController("test_hardware_subscriber")
            controller.connect()
            logger.info("硬件监听服务已启动，等待AI预警消息...")
            controller.start_listening()  # 阻塞式监听
        except Exception as e:
            logger.error(f"订阅者线程异常: {e}", exc_info=True)
        finally:
            if controller:
                try:
                    controller.disconnect()
                except:
                    pass
    
    def publisher_thread():
        """发布者线程函数"""
        nonlocal publisher
        try:
            # 等待订阅者就绪
            time.sleep(SUBSCRIBER_READY_DELAY)
            
            publisher = AIAlertPublisher("test_ai_publisher")
            publisher.connect()
            
            # 场景1：发送低危缺陷消息（不触发彩色警报）
            logger.info("-" * 60)
            logger.info("场景1：AI正常巡检，发现低危缺陷...")
            logger.info("-" * 60)
            
            low_risk_defect = {
                "severity": "low",
                "defect_type": "轻微磨损",
                "confidence": 0.72,
                "timestamp": datetime.now().isoformat(),
                "carriage_no": "哈尔滨-莫斯科-01"
            }
            
            publisher.trigger_hardware_alarm(low_risk_defect)
            time.sleep(1)  # 等待消息处理
            
            # 场景2：发送高危缺陷消息（触发彩色警报）
            logger.info("-" * 60)
            logger.info("场景2：AI发现高危缺陷，触发硬件联动...")
            logger.info("-" * 60)
            
            critical_defect = {
                "severity": "critical",
                "defect_type": "转向架深度裂纹",
                "confidence": 0.95,
                "timestamp": datetime.now().isoformat(),
                "carriage_no": "哈尔滨-莫斯科-03"
            }
            
            publisher.trigger_hardware_alarm(critical_defect)
            time.sleep(TEST_COMPLETION_DELAY)  # 等待消息处理完成
            
            logger.info("-" * 60)
            logger.info("测试完成，准备关闭连接...")
            logger.info("-" * 60)
            
        except Exception as e:
            logger.error(f"发布者线程异常: {e}", exc_info=True)
        finally:
            if publisher:
                try:
                    publisher.disconnect()
                except:
                    pass
            
            # 停止订阅者
            if controller:
                try:
                    controller.stop_listening()
                except:
                    pass
    
    # 启动订阅者线程
    sub_thread = threading.Thread(target=subscriber_thread, daemon=True)
    sub_thread.start()
    
    # 启动发布者线程
    pub_thread = threading.Thread(target=publisher_thread, daemon=False)
    pub_thread.start()
    
    # 等待发布者线程完成
    pub_thread.join()
    
    logger.info("=" * 60)
    logger.info("MQTT物联网软硬联动闭环测试完成！")
    logger.info("=" * 60)


# ==================== 脚本入口 ====================

if __name__ == '__main__':
    """
    脚本入口：执行完整的MQTT物联网软硬联动闭环测试
    
    运行命令:
        python utils/mqtt_hardware_sim.py
    
    预期输出:
        1. 订阅者成功连接并监听消息
        2. 发布者发送低危消息，订阅者输出普通INFO日志
        3. 发布者发送高危消息，订阅者输出红底白字彩色警报
        4. 所有连接优雅关闭
    """
    try:
        run_closed_loop_test()
    except KeyboardInterrupt:
        print("\n用户中断测试")
    except Exception as e:
        logging.error(f"测试执行失败: {e}", exc_info=True)
        raise SystemExit(1)
