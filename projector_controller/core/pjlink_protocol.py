import asyncio
import hashlib
import socket
import threading
import time
from typing import Dict, List, Optional, Any

from ..utils.logger import logger
from ..utils.error_handler import ErrorHandler


class SignalSourceManager:
    """信号源管理类，提供信号源相关的公共方法"""
    # 信号源映射
    SIGNAL_SOURCE_MAP = {
        "RGB": "1",
        "VIDEO": "2",
        "DVI": "3",
        "HDMI": "4",
        "DisplayPort": "5",
        "NETWORK": "6",
        "USB": "7",
        "WIRELESS": "8",
        "OTHER": "9"
    }
    # 反向信号源映射（用于解析响应）
    REVERSE_SIGNAL_SOURCE_MAP = {
        b"1": "RGB",
        b"2": "VIDEO",
        b"3": "DVI",
        b"4": "HDMI",
        b"5": "DisplayPort",
        b"6": "NETWORK",
        b"7": "USB",
        b"8": "WIRELESS",
        b"9": "OTHER"
    }
    # 信号源颜色映射
    SIGNAL_SOURCE_COLOR_MAP = {
        "RGB": "blue",
        "VIDEO": "green",
        "DVI": "purple",
        "HDMI": "orange",
        "DisplayPort": "red",
        "NETWORK": "cyan",
        "USB": "yellow",
        "WIRELESS": "magenta",
        "OTHER": "gray"
    }

    @classmethod
    def get_source_code(cls, source_name: str) -> str:
        """根据信号源名称获取代码
        参数:
            source_name (str): 信号源名称
        返回:
            str: 信号源代码
        """
        return cls.SIGNAL_SOURCE_MAP.get(source_name, "4")  # 默认HDMI

    @classmethod
    def get_source_name(cls, source_code: bytes) -> str:
        """根据信号源代码获取名称
        参数:
            source_code (bytes): 信号源代码
        返回:
            str: 信号源名称
        """
        # 处理更详细的输入源代码，如11, 21等
        if len(source_code) > 1:
            main_code = source_code[:1]
            sub_code = source_code[1:]
            main_source = cls.REVERSE_SIGNAL_SOURCE_MAP.get(main_code, "其他")
            # 优化sub_code.decode()方法，添加编码检测和异常处理
            try:
                # 尝试使用UTF-8编码
                sub_code_str = sub_code.decode('utf-8')
            except UnicodeDecodeError:
                try:
                    # 尝试使用GBK编码
                    sub_code_str = sub_code.decode('gbk')
                except UnicodeDecodeError:
                    # 尝试使用Latin-1编码作为后备
                    sub_code_str = sub_code.decode('latin-1', errors='replace')
            return f"{main_source}{sub_code_str}"
        else:
            # 单字符代码直接映射
            return cls.REVERSE_SIGNAL_SOURCE_MAP.get(source_code, "未知")

    @classmethod
    def get_source_color(cls, source_name: str) -> str:
        """根据信号源名称获取颜色
        参数:
            source_name (str): 信号源名称
        返回:
            str: 信号源颜色
        """
        # 查找匹配的信号源类型
        for source in cls.SIGNAL_SOURCE_COLOR_MAP.keys():
            if source in source_name:
                return cls.SIGNAL_SOURCE_COLOR_MAP[source]
        return "black"

    @classmethod
    def get_all_sources(cls) -> list:
        """获取所有信号源名称
        返回:
            list: 信号源名称列表
        """
        return list(cls.SIGNAL_SOURCE_MAP.keys())


# 静音类型映射
MUTE_TYPE_MAP = {
    "全静音": "31",
    "视频静音": "11",
    "音频静音": "21",
    "取消静音": "30"
}


class PJLinkClient:
    """PJLink 协议客户端实现
    该类提供了与支持 PJLink 协议的设备进行通信的功能，包括：
    - TCP 连接管理（支持连接池）
    - 认证机制处理
    - 命令发送与响应解析
    - 错误处理
    - 完整的指令集支持
    支持的功能：
    - 电源控制（开机/关机）
    - 状态查询（电源、光源、错误等）
    - 输入源控制
    - 音频/视频静音控制
    - 设备信息查询
    - 分辨率查询
    - 光源和过滤器信息查询
    - 音量控制
    - 画面冻结控制
    协议版本支持：
    - PJLink Class 1 命令
    - PJLink Class 2 命令
    """
    # 协议默认端口
    PORT: int = 4352
    # 连接超时时间（秒）
    _TIMEOUT: int = 5
    
    @classmethod
    def get_timeout(cls) -> int:
        """
        获取超时时间，从配置中读取
        返回:
            int: 超时时间（秒）
        """
        try:
            from ..utils.config_manager import load_config
            config = load_config()
            return config.get("device_timeout", cls._TIMEOUT)
        except:
            return cls._TIMEOUT
    
    @classmethod
    def set_timeout(cls, timeout: int):
        """
        设置超时时间
        参数:
            timeout: 超时时间（秒）
        """
        cls._TIMEOUT = timeout
    
    # 为了保持兼容性，使用类变量访问超时时间
    TIMEOUT = property(get_timeout, set_timeout)
    # 连接池管理
    # 格式: {"安全连接标识符": (reader, writer, last_used_time)}
    _connection_pool: Dict[str, tuple] = {}
    # 连接池锁，确保线程安全
    _pool_lock = threading.Lock()
    # 连接池清理线程控制
    _cleanup_running = False
    _cleanup_thread = None
    # 连接池配置
    _pool_config = {
        "cleanup_interval": 60,  # 清理间隔（秒）
        "expire_time": 300,  # 连接过期时间（秒）
        "max_pool_size": 100,  # 最大连接池大小
        "min_pool_size": 0  # 最小连接池大小
    }
    # 状态缓存机制
    _status_cache: Dict[str, tuple] = {}  # {ip: (status_info, timestamp)}
    _cache_lock = threading.Lock()
    _cache_timeout = 30  # 缓存过期时间（秒）
    # 请求队列管理
    _request_queue = asyncio.Queue(maxsize=1000)  # 最大队列大小
    _queue_processing = False
    _queue_lock = threading.Lock()

    @classmethod
    def _generate_connection_key(cls, ip: str, password: str) -> str:
        """生成安全的连接标识符
        参数:
            ip (str): 设备的 IP 地址
            password (str): 设备的认证密码
        返回:
            str: 安全的连接标识符
        """
        # 使用哈希函数生成安全标识符，避免直接在键中包含密码
        combined = f"{ip}:{password}"
        return hashlib.sha256(combined.encode()).hexdigest()

    @classmethod
    async def get_connection(cls, ip: str, password: str) -> tuple[asyncio.StreamReader, asyncio.StreamWriter]:
        """
        获取或创建与设备的连接
        该方法首先检查连接池中是否存在可用的连接，如果存在则返回
        现有连接；如果不存在则创建新连接并进行认证。
        参数:
            ip (str): 设备的 IP 地址
            password (str): 设备的认证密码
        返回:
            tuple: (reader, writer) 二元组，包含异步 IO 流对象
                reader: 用于读取设备响应
                writer: 用于向设备发送命令
        异常:
            asyncio.TimeoutError: 连接超时
            ConnectionRefusedError: 连接被拒绝
            OSError: 网络错误
        """
        key = cls._generate_connection_key(ip, password)
        # 检查连接池
        with cls._pool_lock:
            if key in cls._connection_pool:
                reader, writer, last_used = cls._connection_pool[key]
                # 检查连接是否可用
                if writer and not writer.is_closing():
                    # 更新最后使用时间
                    cls._connection_pool[key] = (reader, writer, time.time())
                    return reader, writer
                # 连接不可用，从池中移除
                del cls._connection_pool[key]
        # 创建新连接
        reader, writer = await asyncio.wait_for(
                asyncio.open_connection(ip, cls.PORT), cls.get_timeout()
            )
        # 处理认证
        auth = await asyncio.wait_for(reader.read(1024), cls.get_timeout())
        if b"PJLINK 1" in auth:
            # 设备需要认证
            challenge = auth.split()[1]
            # 检查安全级别
            writer.write(b"PJLINK 2\r")
            await writer.drain()
            # 接收设备响应
            try:
                sec_auth = await asyncio.wait_for(reader.read(1024), cls.get_timeout())
                if b"PJLINK 2" in sec_auth:
                    # 设备支持 SHA256 认证
                    device_random = sec_auth.split()[2]
                    # 生成控制器随机数
                    import random
                    import string
                    controller_random = ''.join(random.choices(string.hexdigits.lower(), k=32))
                    # 计算 XOR 值
                    device_random_bytes = bytes.fromhex(device_random.decode())
                    controller_random_bytes = bytes.fromhex(controller_random)
                    xor_result = bytes(a ^ b for a, b in zip(device_random_bytes, controller_random_bytes))
                    # 计算 SHA256 哈希值
                    pwd_bytes = password.encode("utf-8")
                    hash_input = xor_result + pwd_bytes
                    hash_str = hashlib.sha256(hash_input).hexdigest()
                    # 发送认证响应
                    auth_response = f"{controller_random}{hash_str}\r"
                    writer.write(auth_response.encode("ascii"))
                    await writer.drain()
                else:
                    # 设备仅支持 MD5 认证
                    pwd_bytes = password.encode("utf-8")
                    # 计算 MD5 哈希值
                    hash_str = hashlib.md5(pwd_bytes + challenge).hexdigest()
                    # 发送认证响应
                    writer.write((hash_str + "\r").encode("ascii"))
                    await writer.drain()
            except asyncio.TimeoutError:
                # 设备可能不支持 Class2 认证，回退到 MD5 认证
                pwd_bytes = password.encode("utf-8")
                # 计算 MD5 哈希值
                hash_str = hashlib.md5(pwd_bytes + challenge).hexdigest()
                # 发送认证响应
                writer.write((hash_str + "\r").encode("ascii"))
                await writer.drain()
        # 添加到连接池
        with cls._pool_lock:
            # 检查连接池大小，防止过度增长
            if len(cls._connection_pool) >= cls._pool_config["max_pool_size"]:
                # 移除最旧的连接
                oldest_key = None
                oldest_time = float('inf')
                for k, (_, _, last_used) in cls._connection_pool.items():
                    if last_used < oldest_time:
                        oldest_time = last_used
                        oldest_key = k
                if oldest_key:
                    try:
                        _, old_writer, _ = cls._connection_pool[oldest_key]
                        if old_writer and not old_writer.is_closing():
                            old_writer.close()
                            await old_writer.wait_closed()
                        del cls._connection_pool[oldest_key]
                    except Exception:
                        pass
            # 添加新连接
            cls._connection_pool[key] = (reader, writer, time.time())
        return reader, writer

    @classmethod
    async def close_connection(cls, ip: str, password: str) -> None:
        """关闭与设备的连接
        该方法从连接池中移除指定设备的连接，并关闭底层的网络连接。
        参数:
            ip (str): 设备的 IP 地址
            password (str): 设备的认证密码
        注意:
            - 该方法会忽略关闭过程中的异常，确保即使连接已损坏也能从池中移除
            - 如果指定的连接不存在于池中，该方法不会执行任何操作
        """
        key = cls._generate_connection_key(ip, password)
        with cls._pool_lock:
            if key in cls._connection_pool:
                _, writer, _ = cls._connection_pool[key]
                if writer and not writer.is_closing():
                    try:
                        writer.close()
                        await writer.wait_closed()
                    except Exception:
                        # 忽略关闭过程中的异常
                        pass
                del cls._connection_pool[key]

    @classmethod
    async def send_command(cls, ip: str, password: str, command: str) -> bytes:
        """发送单条 PJLink 命令，返回响应字节串
        该方法发送指定的 PJLink 命令到设备，并返回设备的响应。
        它会处理连接管理、命令发送、响应接收和错误处理。
        参数:
            ip (str): 设备的 IP 地址
            password (str): 设备的认证密码
            command (str): 要发送的 PJLink 命令（包含终止符 \r）
        返回:
            bytes: 设备返回的响应字节串
        异常:
            Exception:
                - "连接超时: {ip}": 连接超时
                - "连接被拒绝: {ip}": 连接被拒绝
                - "网络错误: {ip} - {e}": 网络错误
                - "设备响应错误: {error_msg}": 设备返回错误响应
            其他异常: 其他未预期的错误
        """
        reader, writer = None, None
        key = cls._generate_connection_key(ip, password)
        retries = 2  # 重试次数
        retry_delay = 1  # 重试间隔（秒）
        
        for attempt in range(retries + 1):
            try:
                # 获取连接
                reader, writer = await cls.get_connection(ip, password)
                try:
                    # 发送命令
                    writer.write(command.encode("ascii"))
                    await writer.drain()
                    # 接收响应
                    resp = await asyncio.wait_for(reader.read(1024), cls.get_timeout())
                    
                    # 检查响应是否为空
                    if not resp:
                        if attempt < retries:
                            # 重试
                            await asyncio.sleep(retry_delay)
                            continue
                        else:
                            raise Exception(f"设备无响应: {ip} (命令: {command.strip()})")
                    
                    # 解析错误响应
                    if b"ERR" in resp:
                        error_code = resp.split(b"=")[1].strip()
                        error_map = {
                            b"ERR1": "未定义命令",
                            b"ERR2": "参数错误",
                            b"ERR3": "不可用时间",
                            b"ERR4": "设备故障"
                        }
                        error_msg = error_map.get(error_code, f"未知错误: {error_code.decode()}")
                        # 对于某些错误，尝试重试
                        if attempt < retries and error_code in [b"ERR3"]:
                            await asyncio.sleep(retry_delay)
                            continue
                        raise Exception(f"设备响应错误: {error_msg}")
                    
                    # 对于电源控制命令，特殊处理
                    if "POWR" in command and b"OK" in resp:
                        # 电源控制命令返回OK，视为成功
                        return resp
                    
                    return resp
                finally:
                    # 确保连接关闭
                    if writer:
                        try:
                            writer.close()
                            await writer.wait_closed()
                        except Exception:
                            # 忽略关闭过程中的异常
                            pass
            except asyncio.TimeoutError as e:
                # 连接超时，从池中移除
                with cls._pool_lock:
                    if key in cls._connection_pool:
                        del cls._connection_pool[key]
                if attempt < retries:
                    # 重试
                    await asyncio.sleep(retry_delay)
                    continue
                else:
                    error = Exception(f"连接超时: {ip} (命令: {command.strip()})")
                    ErrorHandler.handle_error(error, error_type=ErrorHandler.ErrorType.NETWORK,
                                           severity=ErrorHandler.ErrorSeverity.ERROR,
                                           show_message=False)
                    raise error
            except ConnectionRefusedError as e:
                # 连接被拒绝，从池中移除
                with cls._pool_lock:
                    if key in cls._connection_pool:
                        del cls._connection_pool[key]
                if attempt < retries:
                    # 重试
                    await asyncio.sleep(retry_delay)
                    continue
                else:
                    error = Exception(f"连接被拒绝: {ip} (命令: {command.strip()})")
                    ErrorHandler.handle_error(error, error_type=ErrorHandler.ErrorType.NETWORK,
                                           severity=ErrorHandler.ErrorSeverity.ERROR,
                                           show_message=False)
                    raise error
            except OSError as e:
                # 网络错误，从池中移除
                with cls._pool_lock:
                    if key in cls._connection_pool:
                        del cls._connection_pool[key]
                if attempt < retries:
                    # 重试
                    await asyncio.sleep(retry_delay)
                    continue
                else:
                    error = Exception(f"网络错误: {ip} - {e} (命令: {command.strip()})")
                    ErrorHandler.handle_error(error, error_type=ErrorHandler.ErrorType.NETWORK,
                                           severity=ErrorHandler.ErrorSeverity.ERROR,
                                           show_message=False)
                    raise error
            except Exception as e:
                # 其他错误，从池中移除
                with cls._pool_lock:
                    if key in cls._connection_pool:
                        del cls._connection_pool[key]
                if attempt < retries:
                    # 重试
                    await asyncio.sleep(retry_delay)
                    continue
                else:
                    error = Exception(f"命令执行失败: {ip} - {e} (命令: {command.strip()})")
                    ErrorHandler.handle_error(error, error_type=ErrorHandler.ErrorType.UNKNOWN,
                                           severity=ErrorHandler.ErrorSeverity.ERROR,
                                           show_message=False)
                    raise error

    @classmethod
    async def cleanup_pool(cls) -> None:
        """清理过期连接
        该方法检查连接池中的所有连接，移除以下类型的连接：
        1. 过期连接（超过配置的过期时间未使用）
        2. 已关闭或正在关闭的连接
        3. 当连接池大小超过最大限制时，移除最旧的连接
        实现原理:
            - 遍历连接池中的所有连接
            - 检查每个连接的最后使用时间和状态
            - 标记需要移除的连接
            - 关闭并移除标记的连接
            - 当连接池大小超过最大限制时，移除最旧的连接
        注意:
            - 该方法会忽略关闭过程中的异常，确保清理过程不会中断
            - 建议定期调用此方法以防止连接池过大
            - 清理操作是线程安全的
        """
        # 过期时间阈值
        expired_time = time.time() - cls._pool_config["expire_time"]
        with cls._pool_lock:
            # 收集需要移除的连接键
            expired_keys = []
            for key, (_, writer, last_used) in cls._connection_pool.items():
                # 检查是否过期或已关闭
                if last_used < expired_time or (writer and writer.is_closing()):
                    expired_keys.append(key)
            # 关闭并移除过期连接
            for key in expired_keys:
                try:
                    _, writer, _ = cls._connection_pool[key]
                    if writer and not writer.is_closing():
                        try:
                            writer.close()
                            await writer.wait_closed()
                        except Exception as e:
                            # 记录关闭过程中的异常
                            logger.error(f"关闭连接时出错 ({key}): {e}")
                            # 忽略异常，继续清理其他连接
                            pass
                    # 从池中移除
                    del cls._connection_pool[key]
                except Exception as e:
                    # 记录移除过程中的异常
                    logger.error(f"从连接池移除连接时出错 ({key}): {e}")
                    # 忽略异常，继续清理其他连接
                    pass
            # 检查连接池大小是否超过最大限制
            while len(cls._connection_pool) > cls._pool_config["max_pool_size"]:
                # 找出最旧的连接
                oldest_key = None
                oldest_time = float('inf')
                for key, (_, _, last_used) in cls._connection_pool.items():
                    if last_used < oldest_time:
                        oldest_time = last_used
                        oldest_key = key
                # 移除最旧的连接
                if oldest_key:
                    try:
                        _, writer, _ = cls._connection_pool[oldest_key]
                        if writer and not writer.is_closing():
                            try:
                                writer.close()
                                await writer.wait_closed()
                            except Exception as e:
                                logger.error(f"关闭旧连接时出错 ({oldest_key}): {e}")
                                pass
                        del cls._connection_pool[oldest_key]
                        logger.info(f"连接池大小超过限制，移除最旧连接: {oldest_key}")
                    except Exception as e:
                        logger.error(f"移除旧连接时出错 ({oldest_key}): {e}")
                        pass

    @classmethod
    def start_pool_cleanup(cls) -> None:
        """启动连接池定期清理线程
        该方法启动一个后台线程，定期执行连接池清理操作，确保连接池不会过大
        并及时清理过期的连接。
        """
        if not cls._cleanup_running:
            cls._cleanup_running = True
            cls._cleanup_thread = threading.Thread(target=cls._pool_cleanup_loop, daemon=True)
            cls._cleanup_thread.start()
            logger.info("连接池清理线程已启动")

    @classmethod
    def _pool_cleanup_loop(cls) -> None:
        """连接池清理线程的主循环
        定期执行连接池清理操作，检查间隔由配置参数决定。
        """
        # 创建单个事件循环
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            while cls._cleanup_running:
                try:
                    # 执行清理操作
                    loop.run_until_complete(cls.cleanup_pool())
                    # 清理过期缓存
                    cls._cleanup_cache()
                    # 等待指定的清理间隔
                    if cls._cleanup_running:
                        loop.run_until_complete(asyncio.sleep(cls._pool_config["cleanup_interval"]))
                except Exception as e:
                    logger.error(f"连接池清理线程错误: {e}")
                    # 短暂暂停后继续
                    if cls._cleanup_running:
                        loop.run_until_complete(asyncio.sleep(1))
        finally:
            # 关闭事件循环
            loop.close()

    @classmethod
    def get_pool_status(cls) -> Dict[str, Any]:
        """获取连接池状态信息
        返回:
            Dict[str, Any]: 连接池状态信息
        """
        with cls._pool_lock:
            return {
                "size": len(cls._connection_pool),
                "max_size": cls._pool_config["max_pool_size"],
                "cleanup_interval": cls._pool_config["cleanup_interval"],
                "expire_time": cls._pool_config["expire_time"],
                "cleanup_running": cls._cleanup_running
            }

    @classmethod
    def _get_cached_status(cls, ip: str) -> Optional[Dict[str, Any]]:
        """
        获取缓存的设备状态
        参数:
            ip (str): 设备IP地址
        返回:
            Optional[Dict[str, Any]]: 缓存的状态信息，如无缓存或缓存过期则返回None
        """
        with cls._cache_lock:
            if ip in cls._status_cache:
                status_info, timestamp = cls._status_cache[ip]
                if time.time() - timestamp < cls._cache_timeout:
                    return status_info
                # 缓存过期，移除
                del cls._status_cache[ip]
        return None

    @classmethod
    def _set_cached_status(cls, ip: str, status_info: Dict[str, Any]):
        """
        设置设备状态缓存
        参数:
            ip (str): 设备IP地址
            status_info (Dict[str, Any]): 状态信息
        """
        with cls._cache_lock:
            cls._status_cache[ip] = (status_info, time.time())

    @classmethod
    def _cleanup_cache(cls):
        """
        清理过期的缓存
        """
        now = time.time()
        with cls._cache_lock:
            expired_ips = [ip for ip, (_, timestamp) in cls._status_cache.items() 
                          if now - timestamp >= cls._cache_timeout]
            for ip in expired_ips:
                del cls._status_cache[ip]

    @classmethod
    async def _process_request_queue(cls):
        """
        处理请求队列
        """
        with cls._queue_lock:
            if cls._queue_processing:
                return
            cls._queue_processing = True
        
        try:
            while True:
                try:
                    # 尝试获取队列中的请求，超时1秒
                    request = await asyncio.wait_for(cls._request_queue.get(), timeout=1.0)
                    ip, password, callback = request
                    try:
                        # 处理请求
                        status_info = await cls.get_status_direct(ip, password)
                        # 调用回调函数
                        if callback:
                            callback(status_info)
                    except Exception as e:
                        # 处理请求失败
                        ErrorHandler.handle_error(e, error_type=ErrorHandler.ErrorType.NETWORK,
                                               severity=ErrorHandler.ErrorSeverity.ERROR,
                                               show_message=False)
                        if callback:
                            callback({"status": "错误", "lamp_hours": 0, "signal_source": "未知", "error": str(e)})
                    finally:
                        cls._request_queue.task_done()
                except asyncio.TimeoutError:
                    # 队列为空，退出循环
                    break
        finally:
            with cls._queue_lock:
                cls._queue_processing = False

    @classmethod
    async def add_request_to_queue(cls, ip: str, password: str, callback: Optional[Callable] = None):
        """
        将请求添加到队列
        参数:
            ip (str): 设备IP地址
            password (str): 设备密码
            callback (Callable): 回调函数
        """
        try:
            await cls._request_queue.put((ip, password, callback))
            # 启动队列处理
            asyncio.create_task(cls._process_request_queue())
        except asyncio.QueueFull:
            # 队列已满
            error = Exception(f"请求队列已满，请稍后再试")
            ErrorHandler.handle_error(error, error_type=ErrorHandler.ErrorType.SYSTEM,
                                   severity=ErrorHandler.ErrorSeverity.WARNING,
                                   show_message=False)
            if callback:
                callback({"status": "错误", "lamp_hours": 0, "signal_source": "未知", "error": "请求队列已满"})

    @staticmethod
    async def get_status(ip: str, password: str) -> Dict[str, Any]:
        """查询电源、光源时长及信号源"""
        # 首先检查缓存
        cached_status = PJLinkClient._get_cached_status(ip)
        if cached_status:
            return cached_status
        
        # 缓存未命中，直接查询
        status_info = await PJLinkClient.get_status_direct(ip, password)
        
        # 更新缓存
        PJLinkClient._set_cached_status(ip, status_info)
        
        return status_info

    @staticmethod
    async def get_status_direct(ip: str, password: str) -> Dict[str, Any]:
        """直接查询设备状态（不使用缓存）"""
        status: str = "未知"
        lamp_hours: int = 0
        signal_source: str = "未知"
        try:
            # 查询电源状态
            power_resp = await PJLinkClient.send_command(ip, password, "%1POWR ?\r")
            if b"POWR=" in power_resp:
                code = power_resp.split(b"=")[1][:1]
                status_map = {
                    b"0": "关机", 
                    b"1": "开机", 
                    b"2": "冷却", 
                    b"3": "预热"
                }
                status = status_map.get(code, "未知")
            else:
                raise Exception(f"电源状态响应格式错误: {power_resp}")
        except Exception as e:
            raise Exception(f"查询电源状态失败: {e}")
        try:
            # 查询光源状态
            lamp_resp = await PJLinkClient.send_command(ip, password, "%1LAMP ?\r")
            if b"LAMP=" in lamp_resp:
                try:
                    lamp_hours = int(lamp_resp.split(b"=")[1].split()[1])
                except (IndexError, ValueError):
                    raise Exception(f"光源时长格式错误: {lamp_resp}")
            else:
                raise Exception(f"光源状态响应格式错误: {lamp_resp}")
        except Exception as e:
            # 光源查询失败不影响整体状态
            lamp_hours = 0
        try:
            # 查询信号源状态
            if status == "开机":
                input_resp = await PJLinkClient.send_command(ip, password, "%2INPT ?\r")
                if b"INPT=" in input_resp:
                    code = input_resp.split(b"=")[1].strip()
                    signal_source = SignalSourceManager.get_source_name(code)
                else:
                    raise Exception(f"信号源响应格式错误: {input_resp}")
        except Exception as e:
            # 信号源查询失败不影响整体状态
            signal_source = "未知"
        return {"status": status, "lamp_hours": lamp_hours, "signal_source": signal_source}

    @staticmethod
    async def power_on(ip: str, password: str) -> None:
        """开机命令"""
        await PJLinkClient.send_command(ip, password, "%1POWR 1\r")

    @staticmethod
    async def power_off(ip: str, password: str) -> None:
        """关机命令"""
        await PJLinkClient.send_command(ip, password, "%1POWR 0\r")

    @staticmethod
    async def get_input_source(ip: str, password: str) -> str:
        """查询输入源"""
        resp = await PJLinkClient.send_command(ip, password, "%2INPT ?\r")
        if b"INPT=" in resp:
            code = resp.split(b"=")[1].strip()
            return SignalSourceManager.get_source_name(code)
        raise Exception(f"输入源响应格式错误: {resp}")

    @staticmethod
    async def set_input_source(ip: str, password: str, input_code: str) -> None:
        """设置输入源"""
        command = f"%2INPT {input_code}\r"
        resp = await PJLinkClient.send_command(ip, password, command)
        if b"OK" not in resp:
            raise Exception(f"设置输入源失败: {resp}")

    @staticmethod
    async def get_mute_status(ip: str, password: str) -> str:
        """查询静音状态"""
        resp = await PJLinkClient.send_command(ip, password, "%1AVMT ?\r")
        if b"AVMT=" in resp:
            mute_code = resp.split(b"=")[1].strip().decode()
            return mute_code
        raise Exception(f"静音状态响应格式错误: {resp}")

    @staticmethod
    async def set_mute(ip: str, password: str, video_mute: bool, audio_mute: bool) -> None:
        """设置静音状态"""
        if video_mute and audio_mute:
            command = "%1AVMT 31\r"
        elif video_mute:
            command = "%1AVMT 11\r"
        elif audio_mute:
            command = "%1AVMT 21\r"
        else:
            command = "%1AVMT 30\r"
        resp = await PJLinkClient.send_command(ip, password, command)
        if b"OK" not in resp:
            raise Exception(f"设置静音失败: {resp}")

    @staticmethod
    async def get_error_status(ip: str, password: str) -> str:
        """查询错误状态"""
        resp = await PJLinkClient.send_command(ip, password, "%1ERST ?\r")
        if b"ERST=" in resp:
            error_code = resp.split(b"=")[1].strip().decode()
            return error_code
        raise Exception(f"错误状态响应格式错误: {resp}")

    @staticmethod
    async def get_power_status(ip: str, password: str) -> str:
        """查询电源状态"""
        resp = await PJLinkClient.send_command(ip, password, "%1POWR ?\r")
        if b"POWR=" in resp:
            code = resp.split(b"=")[1][:1]
            status_map = {
                b"0": "关机", 
                b"1": "开机", 
                b"2": "冷却", 
                b"3": "预热"
            }
            status = status_map.get(code, "未知")
            return status
        raise Exception(f"电源状态响应格式错误: {resp}")

    @staticmethod
    async def get_input_status(ip: str, password: str) -> str:
        """查询输入状态"""
        resp = await PJLinkClient.send_command(ip, password, "%2INPT ?\r")
        if b"INPT=" in resp:
            code = resp.split(b"=")[1].strip()
            return SignalSourceManager.get_source_name(code)
        raise Exception(f"输入状态响应格式错误: {resp}")

    @staticmethod
    async def get_lamp_info(ip: str, password: str) -> list:
        """查询光源信息"""
        resp = await PJLinkClient.send_command(ip, password, "%1LAMP ?\r")
        if b"LAMP=" in resp:
            lamp_info = resp.split(b"=")[1].strip().decode().split()
            return lamp_info
        raise Exception(f"光源信息响应格式错误: {resp}")

    async def close(self):
        """关闭连接"""
        # 这个方法留空，因为连接管理是通过类方法处理的
        pass

    @staticmethod
    async def get_manufacturer_name(ip: str, password: str) -> str:
        """查询制造商名称"""
        return await PJLinkClient.get_manufacture_info(ip, password)

    @staticmethod
    async def get_product_name(ip: str, password: str) -> str:
        """查询产品名称"""
        return await PJLinkClient.get_product_info(ip, password)

    @staticmethod
    async def get_class_information(ip: str, password: str) -> str:
        """查询PJLink类信息"""
        return await PJLinkClient.get_class_info(ip, password)

    @staticmethod
    async def get_input_terminal_name(ip: str, password: str, input_code: str) -> str:
        """查询输入端子名称"""
        return await PJLinkClient.get_input_name(ip, password, input_code)

    @staticmethod
    async def get_projector_name(ip: str, password: str) -> str:
        """查询投影机名称"""
        resp = await PJLinkClient.send_command(ip, password, "%1NAME ?\r")
        if b"NAME=" in resp:
            name = resp.split(b"=")[1].strip().decode()
            return name
        raise Exception(f"投影机名称响应格式错误: {resp}")

    @staticmethod
    async def get_manufacture_info(ip: str, password: str) -> str:
        """查询制造商信息"""
        resp = await PJLinkClient.send_command(ip, password, "%1INF1 ?\r")
        if b"INF1=" in resp:
            info = resp.split(b"=")[1].strip().decode()
            return info
        raise Exception(f"制造商信息响应格式错误: {resp}")

    @staticmethod
    async def get_product_info(ip: str, password: str) -> str:
        """查询产品信息"""
        resp = await PJLinkClient.send_command(ip, password, "%1INF2 ?\r")
        if b"INF2=" in resp:
            info = resp.split(b"=")[1].strip().decode()
            return info
        raise Exception(f"产品信息响应格式错误: {resp}")

    @staticmethod
    async def get_input_list(ip: str, password: str) -> List[str]:
        """查询输入源列表"""
        resp = await PJLinkClient.send_command(ip, password, "%1INST ?\r")
        if b"INST=" in resp:
            input_list = resp.split(b"=")[1].strip().decode().split()
            return input_list
        raise Exception(f"输入源列表响应格式错误: {resp}")

    @staticmethod
    async def get_freeze_status(ip: str, password: str) -> str:
        """查询画面冻结状态"""
        resp = await PJLinkClient.send_command(ip, password, "%2FREZ ?\r")
        if b"FREZ=" in resp:
            freeze_status = resp.split(b"=")[1].strip().decode()
            return freeze_status
        raise Exception(f"画面冻结状态响应格式错误: {resp}")

    @staticmethod
    async def set_freeze(ip: str, password: str, freeze: bool) -> None:
        """设置画面冻结状态"""
        command = f"%2FREZ {'1' if freeze else '0'}\r"
        resp = await PJLinkClient.send_command(ip, password, command)
        if b"OK" not in resp:
            raise Exception(f"设置画面冻结失败: {resp}")

    @staticmethod
    async def set_volume(ip: str, password: str, volume: int) -> None:
        """设置音量"""
        # 确保音量值在0-100范围内
        volume = max(0, min(100, volume))
        command = f"%2SVOL {volume}\r"
        resp = await PJLinkClient.send_command(ip, password, command)
        if b"OK" not in resp:
            raise Exception(f"设置音量失败: {resp}")

    @staticmethod
    async def get_volume(ip: str, password: str) -> int:
        """查询音量"""
        resp = await PJLinkClient.send_command(ip, password, "%2SVOL ?\r")
        if b"SVOL=" in resp:
            volume = int(resp.split(b"=")[1].strip())
            return volume
        raise Exception(f"音量响应格式错误: {resp}")

    @staticmethod
    async def get_class_info(ip: str, password: str) -> str:
        """查询设备支持的PJLink类"""
        resp = await PJLinkClient.send_command(ip, password, "%1CLSS ?\r")
        if b"CLSS=" in resp:
            class_info = resp.split(b"=")[1].strip().decode()
            return class_info
        raise Exception(f"设备类信息响应格式错误: {resp}")

    @staticmethod
    async def get_serial_number(ip: str, password: str) -> str:
        """查询序列号"""
        resp = await PJLinkClient.send_command(ip, password, "%2SNUM ?\r")
        if b"SNUM=" in resp:
            serial_number = resp.split(b"=")[1].strip().decode()
            return serial_number
        raise Exception(f"序列号响应格式错误: {resp}")

    @staticmethod
    async def get_software_version(ip: str, password: str) -> str:
        """查询软件版本"""
        resp = await PJLinkClient.send_command(ip, password, "%2SVER ?\r")
        if b"SVER=" in resp:
            software_version = resp.split(b"=")[1].strip().decode()
            return software_version
        raise Exception(f"软件版本响应格式错误: {resp}")

    @staticmethod
    async def get_input_name(ip: str, password: str, input_code: str) -> str:
        """查询输入端子名称"""
        resp = await PJLinkClient.send_command(ip, password, f"%2INNM ? {input_code}\r")
        if b"INNM=" in resp:
            input_name = resp.split(b"=")[1].strip().decode()
            return input_name
        raise Exception(f"输入端子名称响应格式错误: {resp}")

    @staticmethod
    async def get_input_resolution(ip: str, password: str) -> str:
        """查询输入分辨率"""
        resp = await PJLinkClient.send_command(ip, password, "%2IRES ?\r")
        if b"IRES=" in resp:
            input_resolution = resp.split(b"=")[1].strip().decode()
            return input_resolution
        raise Exception(f"输入分辨率响应格式错误: {resp}")

    @staticmethod
    async def get_recommend_resolution(ip: str, password: str) -> str:
        """查询推荐分辨率"""
        resp = await PJLinkClient.send_command(ip, password, "%2RRES ?\r")
        if b"RRES=" in resp:
            recommend_resolution = resp.split(b"=")[1].strip().decode()
            return recommend_resolution
        raise Exception(f"推荐分辨率响应格式错误: {resp}")

    @staticmethod
    async def get_filter_hours(ip: str, password: str) -> str:
        """查询过滤器使用时间"""
        resp = await PJLinkClient.send_command(ip, password, "%1FILT ?\r")
        if b"FILT=" in resp:
            filter_hours = resp.split(b"=")[1].strip().decode()
            return filter_hours
        raise Exception(f"过滤器使用时间响应格式错误: {resp}")

    @staticmethod
    async def get_lamp_model(ip: str, password: str) -> str:
        """查询灯泡更换型号"""
        resp = await PJLinkClient.send_command(ip, password, "%2RLMP ?\r")
        if b"RLMP=" in resp:
            lamp_model = resp.split(b"=")[1].strip().decode()
            return lamp_model
        raise Exception(f"灯泡更换型号响应格式错误: {resp}")

    @staticmethod
    async def get_filter_model(ip: str, password: str) -> str:
        """查询过滤器更换型号"""
        resp = await PJLinkClient.send_command(ip, password, "%2RFIL ?\r")
        if b"RFIL=" in resp:
            filter_model = resp.split(b"=")[1].strip().decode()
            return filter_model
        raise Exception(f"过滤器更换型号响应格式错误: {resp}")

    @staticmethod
    async def get_other_info(ip: str, password: str) -> str:
        """查询其他信息"""
        resp = await PJLinkClient.send_command(ip, password, "%1INFO ?\r")
        if b"INFO=" in resp:
            other_info = resp.split(b"=")[1].strip().decode()
            return other_info
        raise Exception(f"其他信息响应格式错误: {resp}")

    @staticmethod
    async def set_microphone_volume(ip: str, password: str, increase: bool) -> None:
        """设置麦克风音量
        参数:
            ip (str): 设备的 IP 地址
            password (str): 设备的认证密码
            increase (bool): True 增加音量，False 减少音量
        """
        command = f"%2MVOL {'1' if increase else '0'}\r"
        resp = await PJLinkClient.send_command(ip, password, command)
        if b"OK" not in resp:
            raise Exception(f"设置麦克风音量失败: {resp}")

    @staticmethod
    async def get_microphone_volume(ip: str, password: str) -> int:
        """查询麦克风音量"""
        resp = await PJLinkClient.send_command(ip, password, "%2MVOL ?\r")
        if b"MVOL=" in resp:
            volume = int(resp.split(b"=")[1].strip())
            return volume
        raise Exception(f"麦克风音量响应格式错误: {resp}")
