from typing import Dict, List, Optional, Any

from .pjlink_protocol import PJLinkClient
from ..utils.logger import logger
from ..utils.error_handler import ErrorHandler


class Projector:
    """投影机设备类，封装设备信息和状态"""
    def __init__(self, name: str, ip: str, password: str = ""):
        """
        初始化投影机对象
        参数:
            name (str): 设备名称
            ip (str): 设备IP地址
            password (str): 设备密码
        """
        self.name: str = name
        self.ip: str = ip
        self.password: str = password
        self.status: str = "未知"
        self.lamp_hours: int = 0
        self.signal_source: str = "未知"

    def to_dict(self) -> Dict[str, Any]:
        """
        将设备信息转换为字典
        返回:
            Dict[str, Any]: 设备信息字典
        """
        return {
            "name": self.name,
            "ip": self.ip,
            "password": self.password,
            "status": self.status,
            "lamp_hours": self.lamp_hours,
            "signal_source": self.signal_source,
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> 'Projector':
        """
        从字典创建设备对象
        参数:
            d (Dict[str, Any]): 设备信息字典
        返回:
            Projector: 设备对象
        """
        proj = cls(
            d["name"],
            d["ip"],
            d.get("password", ""),
        )
        proj.status = d.get("status", "未知")
        proj.lamp_hours = d.get("lamp_hours", 0)
        proj.signal_source = d.get("signal_source", "未知")
        return proj


class DeviceManager:
    """设备管理器，提供设备的CRUD操作和状态管理"""
    def __init__(self):
        """初始化设备管理器"""
        self.projectors: List[Projector] = []
        # 使用字典存储设备，以IP为键，提高查找效率
        self._projector_dict: Dict[str, Projector] = {}

    def _handle_error(self, e: Exception, error_type: str, severity: str) -> None:
        """
        统一处理错误
        参数:
            e (Exception): 错误对象
            error_type (str): 错误类型
            severity (str): 错误严重程度
        """
        ErrorHandler.handle_error(e, error_type=error_type,
                               severity=severity,
                               show_message=False)

    def _find_projector_index(self, ip: str) -> Optional[int]:
        """
        查找设备索引
        参数:
            ip (str): 设备IP地址
        返回:
            Optional[int]: 设备索引或None
        """
        for i, p in enumerate(self.projectors):
            if p.ip == ip:
                return i
        return None

    def _update_projector_dict(self):
        """
        更新设备字典
        """
        self._projector_dict = {p.ip: p for p in self.projectors}

    def add_projector(self, projector: Projector) -> bool:
        """
        添加设备
        参数:
            projector (Projector): 设备对象
        返回:
            bool: 添加是否成功
        """
        try:
            # 检查IP是否已存在
            if projector.ip in self._projector_dict:
                logger.warning(f"设备IP已存在: {projector.ip}")
                return False
            
            self.projectors.append(projector)
            self._update_projector_dict()
            logger.info(f"添加设备成功: {projector.name} ({projector.ip})")
            return True
        except Exception as e:
            self._handle_error(e, ErrorHandler.ErrorType.SYSTEM, ErrorHandler.ErrorSeverity.ERROR)
            return False

    def update_projector(self, projector: Projector) -> bool:
        """
        更新设备信息
        参数:
            projector (Projector): 设备对象
        返回:
            bool: 更新是否成功
        """
        try:
            index = self._find_projector_index(projector.ip)
            if index is not None:
                self.projectors[index] = projector
                self._update_projector_dict()
                logger.info(f"更新设备成功: {projector.name} ({projector.ip})")
                return True
            logger.warning(f"设备不存在: {projector.ip}")
            return False
        except Exception as e:
            self._handle_error(e, ErrorHandler.ErrorType.SYSTEM, ErrorHandler.ErrorSeverity.ERROR)
            return False

    def delete_projector(self, ip: str) -> bool:
        """
        删除设备
        参数:
            ip (str): 设备IP地址
        返回:
            bool: 删除是否成功
        """
        try:
            index = self._find_projector_index(ip)
            if index is not None:
                deleted_projector = self.projectors.pop(index)
                self._update_projector_dict()
                logger.info(f"删除设备成功: {deleted_projector.name} ({deleted_projector.ip})")
                return True
            logger.warning(f"设备不存在: {ip}")
            return False
        except Exception as e:
            self._handle_error(e, ErrorHandler.ErrorType.SYSTEM, ErrorHandler.ErrorSeverity.ERROR)
            return False

    def get_projector(self, ip: str) -> Optional[Projector]:
        """
        获取设备
        参数:
            ip (str): 设备IP地址
        返回:
            Optional[Projector]: 设备对象或None
        """
        return self._projector_dict.get(ip)

    def get_all_projectors(self) -> List[Projector]:
        """
        获取所有设备
        返回:
            List[Projector]: 设备列表
        """
        return self.projectors

    def clear_projectors(self) -> None:
        """
        清空设备列表
        """
        self.projectors.clear()
        self._projector_dict.clear()
        logger.info("设备列表已清空")

    def count_projectors(self) -> int:
        """
        统计设备数量
        返回:
            int: 设备数量
        """
        return len(self.projectors)

    async def update_projector_status(self, projector: Projector) -> bool:
        """
        更新设备状态
        参数:
            projector (Projector): 设备对象
        返回:
            bool: 更新是否成功
        """
        try:
            status_info = await PJLinkClient.get_status(projector.ip, projector.password)
            projector.status = status_info.get("status", "未知")
            projector.lamp_hours = status_info.get("lamp_hours", 0)
            projector.signal_source = status_info.get("signal_source", "未知")
            logger.debug(f"更新设备状态成功: {projector.name} - {projector.status}")
            return True
        except Exception as e:
            self._handle_error(e, ErrorHandler.ErrorType.NETWORK, ErrorHandler.ErrorSeverity.WARNING)
            return False

    async def update_all_status(self) -> Dict[str, bool]:
        """
        更新所有设备状态
        返回:
            Dict[str, bool]: 每个设备的更新结果
        """
        import asyncio
        # 使用异步并发方式更新所有设备状态
        tasks = {projector.ip: self.update_projector_status(projector) for projector in self.projectors}
        # 并发执行所有任务
        results = await asyncio.gather(*tasks.values(), return_exceptions=True)
        # 整理结果
        update_results = {}
        for (ip, task), result in zip(tasks.items(), results):
            if isinstance(result, bool):
                update_results[ip] = result
            else:
                # 任务执行异常，标记为失败
                update_results[ip] = False
        return update_results

    def to_dict_list(self) -> List[Dict[str, Any]]:
        """
        将设备列表转换为字典列表
        返回:
            List[Dict[str, Any]]: 设备信息字典列表
        """
        return [p.to_dict() for p in self.projectors]

    def from_dict_list(self, dict_list: List[Dict[str, Any]]) -> None:
        """
        从字典列表创建设备列表
        参数:
            dict_list (List[Dict[str, Any]]): 设备信息字典列表
        """
        self.projectors = [Projector.from_dict(d) for d in dict_list]
        self._update_projector_dict()
        logger.info(f"从字典列表加载设备成功，共 {len(self.projectors)} 台设备")
