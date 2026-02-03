from typing import Dict, List, Optional, Any

from ..utils.logger import logger
from ..utils.error_handler import ErrorHandler
from ..utils.config_manager import load_config
from .pjlink_protocol import PJLinkClient
from .device_manager import Projector


class StatusMonitor:
    """状态监控器，负责设备状态的监控和错误解析"""
    # 默认阈值配置
    DEFAULT_THRESHOLDS = {
        "consecutive_errors": 3,
        "response_time": 3.0,
        "lamp_hours": 2000
    }
    
    def __init__(self):
        """初始化状态监控器"""
        self.error_thresholds = {
            "network_error_count": 3,  # 网络错误阈值
            "consecutive_failure_count": 5,  # 连续失败阈值
            "lamp_hours_warning": 2000,  # 光源时长警告阈值
            "lamp_hours_critical": 3000,  # 光源时长临界阈值
        }
        self.device_error_counts = {}  # 设备错误计数

    def analyze_error(self, error: Exception, device_ip: str) -> Dict[str, Any]:
        """
        分析错误
        参数:
            error (Exception): 错误对象
            device_ip (str): 设备IP地址
        返回:
            Dict[str, Any]: 错误分析结果
        """
        # 确定错误类型
        error_type = ErrorHandler._determine_error_type(error)
        # 确定错误严重程度
        severity = ErrorHandler._determine_severity(error)
        
        # 更新错误计数
        self._update_error_count(device_ip, error_type)
        
        # 检查是否达到阈值
        threshold_reached = self._check_thresholds(device_ip, error_type)
        
        return {
            "error_type": error_type,
            "severity": severity,
            "error_message": str(error),
            "threshold_reached": threshold_reached,
            "device_ip": device_ip
        }

    def _update_error_count(self, device_ip: str, error_type: str):
        """
        更新设备错误计数
        参数:
            device_ip (str): 设备IP地址
            error_type (str): 错误类型
        """
        if device_ip not in self.device_error_counts:
            self.device_error_counts[device_ip] = {
                "network_error_count": 0,
                "consecutive_failure_count": 0,
                "last_error_time": None
            }
        
        if error_type == ErrorHandler.ErrorType.NETWORK:
            self.device_error_counts[device_ip]["network_error_count"] += 1
        
        self.device_error_counts[device_ip]["consecutive_failure_count"] += 1
        self.device_error_counts[device_ip]["last_error_time"] = "now"  # 实际应用中应该使用时间戳

    def _check_thresholds(self, device_ip: str, error_type: str) -> bool:
        """
        检查是否达到阈值
        参数:
            device_ip (str): 设备IP地址
            error_type (str): 错误类型
        返回:
            bool: 是否达到阈值
        """
        if device_ip not in self.device_error_counts:
            return False
        
        counts = self.device_error_counts[device_ip]
        
        # 检查网络错误阈值
        if error_type == ErrorHandler.ErrorType.NETWORK:
            if counts["network_error_count"] >= self.error_thresholds["network_error_count"]:
                logger.warning(f"设备 {device_ip} 网络错误达到阈值: {counts['network_error_count']}")
                return True
        
        # 检查连续失败阈值
        if counts["consecutive_failure_count"] >= self.error_thresholds["consecutive_failure_count"]:
            logger.warning(f"设备 {device_ip} 连续失败达到阈值: {counts['consecutive_failure_count']}")
            return True
        
        return False

    def reset_error_count(self, device_ip: str):
        """
        重置设备错误计数
        参数:
            device_ip (str): 设备IP地址
        """
        if device_ip in self.device_error_counts:
            self.device_error_counts[device_ip] = {
                "network_error_count": 0,
                "consecutive_failure_count": 0,
                "last_error_time": None
            }
            logger.info(f"重置设备 {device_ip} 错误计数")

    def check_lamp_hours(self, projector: Projector) -> Dict[str, Any]:
        """
        检查光源时长
        参数:
            projector (Projector): 投影机对象
        返回:
            Dict[str, Any]: 光源时长检查结果
        """
        lamp_hours = projector.lamp_hours
        status = "正常"
        message = ""
        
        if lamp_hours >= self.error_thresholds["lamp_hours_critical"]:
            status = "临界"
            message = f"光源时长已达到临界值: {lamp_hours}小时"
        elif lamp_hours >= self.error_thresholds["lamp_hours_warning"]:
            status = "警告"
            message = f"光源时长已达到警告值: {lamp_hours}小时"
        
        return {
            "status": status,
            "message": message,
            "lamp_hours": lamp_hours,
            "warning_threshold": self.error_thresholds["lamp_hours_warning"],
            "critical_threshold": self.error_thresholds["lamp_hours_critical"]
        }

    async def check_device_status(self, projector: Projector) -> Dict[str, Any]:
        """
        检查设备状态
        参数:
            projector (Projector): 投影机对象
        返回:
            Dict[str, Any]: 设备状态检查结果
        """
        try:
            # 检查设备状态
            status_info = await PJLinkClient.get_status(projector.ip, projector.password)
            
            # 重置错误计数
            self.reset_error_count(projector.ip)
            
            # 检查光源时长
            lamp_check = self.check_lamp_hours(projector)
            
            return {
                "status": "正常",
                "device_status": status_info,
                "lamp_check": lamp_check,
                "error": None
            }
        except Exception as e:
            # 分析错误
            error_analysis = self.analyze_error(e, projector.ip)
            
            return {
                "status": "错误",
                "device_status": None,
                "lamp_check": None,
                "error": error_analysis
            }

    def update_thresholds(self, thresholds: Dict[str, int]):
        """
        更新阈值
        参数:
            thresholds (Dict[str, int]): 阈值字典
        """
        self.error_thresholds.update(thresholds)
        logger.info(f"更新阈值: {thresholds}")

    def get_thresholds(self) -> Dict[str, int]:
        """
        获取阈值
        返回:
            Dict[str, int]: 阈值字典
        """
        return self.error_thresholds

    def get_error_counts(self) -> Dict[str, Dict[str, int]]:
        """
        获取错误计数
        返回:
            Dict[str, Dict[str, int]]: 设备错误计数
        """
        return self.device_error_counts

    def clear_error_counts(self):
        """
        清除所有错误计数
        """
        self.device_error_counts.clear()
        logger.info("清除所有错误计数")

    def load_thresholds(self):
        """
        从配置文件加载阈值
        """
        try:
            config = load_config()
            if "thresholds" in config:
                thresholds = config["thresholds"]
                # 更新错误阈值
                if "lamp_hours" in thresholds:
                    self.error_thresholds["lamp_hours_warning"] = thresholds["lamp_hours"]
                if "filter_hours" in thresholds:
                    # 添加滤网时长阈值（如果不存在）
                    if "filter_hours_warning" not in self.error_thresholds:
                        self.error_thresholds["filter_hours_warning"] = thresholds["filter_hours"]
                    else:
                        self.error_thresholds["filter_hours_warning"] = thresholds["filter_hours"]
                logger.info(f"从配置文件加载阈值: {thresholds}")
        except Exception as e:
            logger.error(f"加载阈值失败: {e}")
            # 使用默认阈值
            self.error_thresholds = {
                "network_error_count": 3,  # 网络错误阈值
                "consecutive_failure_count": 5,  # 连续失败阈值
                "lamp_hours_warning": 2000,  # 光源时长警告阈值
                "lamp_hours_critical": 3000,  # 光源时长临界阈值
                "filter_hours_warning": 500,  # 滤网时长警告阈值
            }
            logger.info("使用默认阈值")
