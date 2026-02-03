import socket
import ipaddress
import asyncio
import concurrent.futures
import time
from typing import List, Dict, Optional, Any

from .logger import logger
from .error_handler import ErrorHandler


class NetworkUtils:
    """网络工具类，提供网络相关的工具函数"""

    @staticmethod
    def validate_ip(ip: str) -> bool:
        """
        验证IP地址格式
        参数:
            ip (str): IP地址
        返回:
            bool: IP地址是否有效
        """
        try:
            ipaddress.IPv4Address(ip)
            return True
        except ipaddress.AddressValueError:
            return False

    @staticmethod
    def validate_cidr(cidr: str) -> bool:
        """
        验证CIDR格式
        参数:
            cidr (str): CIDR字符串
        返回:
            bool: CIDR格式是否正确
        """
        try:
            # 检查是否包含子网掩码
            if '/' not in cidr:
                return False
            
            # 尝试解析CIDR
            ipaddress.ip_network(cidr, strict=False)
            return True
        except Exception:
            return False

    @staticmethod
    def get_local_ip() -> str:
        """
        获取本地IP地址
        返回:
            str: 本地IP地址
        """
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(('8.8.8.8', 80))
            local_ip = s.getsockname()[0]
            s.close()
            return local_ip
        except Exception as e:
            ErrorHandler.handle_error(e, error_type=ErrorHandler.ErrorType.NETWORK,
                                   severity=ErrorHandler.ErrorSeverity.WARNING,
                                   show_message=False)
            return "192.168.1.1"

    @staticmethod
    def generate_ip_range(start_ip: str, end_ip: str) -> List[str]:
        """
        生成IP范围
        参数:
            start_ip (str): 起始IP
            end_ip (str): 结束IP
        返回:
            List[str]: IP地址列表
        """
        try:
            start_addr = ipaddress.IPv4Address(start_ip)
            end_addr = ipaddress.IPv4Address(end_ip)
            
            if start_addr > end_addr:
                raise ValueError("起始IP不能大于结束IP")
            
            # 优化IP生成方式，使用列表推导式
            ip_list = [str(ipaddress.IPv4Address(ip)) for ip in range(int(start_addr), int(end_addr) + 1)]
            return ip_list
        except Exception as e:
            ErrorHandler.handle_error(e, error_type=ErrorHandler.ErrorType.NETWORK,
                                   severity=ErrorHandler.ErrorSeverity.ERROR,
                                   show_message=False)
            return []

    @staticmethod
    def generate_cidr_ips(cidr: str) -> List[str]:
        """
        生成CIDR网段的IP地址列表
        参数:
            cidr (str): CIDR格式的网段
        返回:
            List[str]: IP地址列表
        """
        try:
            network = ipaddress.ip_network(cidr, strict=False)
            return [str(ip) for ip in network.hosts()]
        except Exception as e:
            ErrorHandler.handle_error(e, error_type=ErrorHandler.ErrorType.NETWORK,
                                   severity=ErrorHandler.ErrorSeverity.ERROR,
                                   show_message=False)
            return []

    @staticmethod
    async def scan_port(ip: str, port: int, timeout: float = 2.0) -> bool:
        """
        扫描端口
        参数:
            ip (str): IP地址
            port (int): 端口号
            timeout (float): 超时时间
        返回:
            bool: 端口是否开放
        """
        try:
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(ip, port), timeout
            )
            writer.close()
            await writer.wait_closed()
            return True
        except (asyncio.TimeoutError, ConnectionRefusedError, OSError):
            return False
        except Exception as e:
            ErrorHandler.handle_error(e, error_type=ErrorHandler.ErrorType.NETWORK,
                                   severity=ErrorHandler.ErrorSeverity.WARNING,
                                   show_message=False)
            return False

    @staticmethod
    async def scan_ip_range(ip_list: List[str], port: int = 4352, timeout: float = 2.0) -> List[str]:
        """
        扫描IP范围
        参数:
            ip_list (List[str]): IP地址列表
            port (int): 端口号
            timeout (float): 超时时间
        返回:
            List[str]: 开放端口的IP地址列表
        """
        open_ips = []
        
        async def scan_single(ip):
            if await NetworkUtils.scan_port(ip, port, timeout):
                open_ips.append(ip)
                logger.info(f"发现开放端口: {ip}:{port}")
        
        tasks = [scan_single(ip) for ip in ip_list]
        await asyncio.gather(*tasks)
        
        return open_ips

    @staticmethod
    def broadcast_search(port: int = 4352, timeout: int = 30) -> List[Dict[str, str]]:
        """
        广播搜索
        参数:
            port (int): 端口号
            timeout (int): 超时时间
        返回:
            List[Dict[str, str]]: 发现的设备列表
        """
        found_devices = []
        found_macs = set()
        
        try:
            # 创建UDP socket
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            sock.settimeout(0.5)
            
            # 发送广播命令
            sock.sendto(b"%2SRCH\r", ('<broadcast>', port))
            logger.info("已发送广播搜索命令")
            
            # 接收响应
            start_time = time.time()
            while time.time() - start_time < timeout:
                try:
                    data, addr = sock.recvfrom(1024)
                    if b"%2ACKN=" in data:
                        mac = data.split(b"=", 1)[1].decode().strip()
                        ip = addr[0]
                        
                        if mac not in found_macs:
                            found_macs.add(mac)
                            found_devices.append({
                                "ip": ip,
                                "mac": mac,
                                "name": "未知"
                            })
                            logger.info(f"发现设备: IP={ip}, MAC={mac}")
                except socket.timeout:
                    continue
        except Exception as e:
            ErrorHandler.handle_error(e, error_type=ErrorHandler.ErrorType.NETWORK,
                                   severity=ErrorHandler.ErrorSeverity.ERROR,
                                   show_message=False)
        finally:
            if 'sock' in locals():
                sock.close()
        
        return found_devices


class PortScanner:
    """端口扫描器"""
    
    def __init__(self, timeout: float = 2.0):
        """
        初始化端口扫描器
        参数:
            timeout: 超时时间（秒）
        """
        self.timeout = timeout
    
    def scan_port(self, ip: str, port: int = 4352) -> bool:
        """
        扫描单个端口
        参数:
            ip: IP地址
            port: 端口号
        返回:
            bool: 端口是否开放
        """
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(self.timeout)
            result = sock.connect_ex((ip, port))
            sock.close()
            return result == 0
        except Exception:
            return False
    
    def scan_ip_range(self, start_ip: str, end_ip: str, port: int = 4352, threads: int = 20) -> List[Dict[str, Any]]:
        """
        扫描IP范围
        参数:
            start_ip: 起始IP
            end_ip: 结束IP
            port: 端口号
            threads: 线程数
        返回:
            List[Dict[str, Any]]: 发现的设备列表
        """
        devices = []
        
        # 生成IP范围
        ip_list = NetworkUtils.generate_ip_range(start_ip, end_ip)
        if not ip_list:
            return devices
        
        # 限制线程数，防止系统资源过度消耗
        max_threads = min(threads, 50)  # 最多50个线程
        
        # 多线程扫描
        with concurrent.futures.ThreadPoolExecutor(max_workers=max_threads) as executor:
            # 批量提交任务，减少线程创建开销
            future_to_ip = {executor.submit(self.scan_port, ip, port): ip for ip in ip_list}
            for future in concurrent.futures.as_completed(future_to_ip):
                ip = future_to_ip[future]
                try:
                    if future.result():
                        devices.append({"ip": ip, "name": "未知", "model": "未知", "status": "在线"})
                except Exception:
                    pass
        
        return devices
    
    def scan_cidr(self, cidr: str, port: int = 4352, threads: int = 20) -> List[Dict[str, Any]]:
        """
        扫描CIDR网段
        参数:
            cidr: CIDR网段
            port: 端口号
            threads: 线程数
        返回:
            List[Dict[str, Any]]: 发现的设备列表
        """
        devices = []
        
        # 生成CIDR网段的IP列表
        ip_list = NetworkUtils.generate_cidr_ips(cidr)
        if not ip_list:
            return devices
        
        # 限制线程数，防止系统资源过度消耗
        max_threads = min(threads, 50)  # 最多50个线程
        
        # 多线程扫描
        with concurrent.futures.ThreadPoolExecutor(max_workers=max_threads) as executor:
            # 批量提交任务，减少线程创建开销
            future_to_ip = {executor.submit(self.scan_port, ip, port): ip for ip in ip_list}
            for future in concurrent.futures.as_completed(future_to_ip):
                ip = future_to_ip[future]
                try:
                    if future.result():
                        devices.append({"ip": ip, "name": "未知", "model": "未知", "status": "在线"})
                except Exception:
                    pass
        
        return devices
    
    def broadcast_scan(self, port: int = 4352) -> List[Dict[str, Any]]:
        """
        广播扫描
        参数:
            port: 端口号
        返回:
            List[Dict[str, Any]]: 发现的设备列表
        """
        found_devices = []
        
        # 使用NetworkUtils的broadcast_search方法
        devices = NetworkUtils.broadcast_search(port, 10)  # 10秒超时
        
        # 转换设备格式
        for device in devices:
            found_devices.append({
                "ip": device["ip"],
                "name": device["name"],
                "model": "未知",
                "status": "在线"
            })
        
        return found_devices



