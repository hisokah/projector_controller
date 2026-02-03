from typing import Callable, Optional
import socket
import asyncio
import traceback


class ErrorHandler:
    """错误处理类，提供统一的错误处理机制"""
    # 错误类型枚举
    class ErrorType:
        NETWORK = "网络错误"
        PROTOCOL = "协议错误"
        CONFIG = "配置错误"
        UI = "界面错误"
        SYSTEM = "系统错误"
        UNKNOWN = "未知错误"

    # 错误严重程度
    class ErrorSeverity:
        INFO = "信息"
        WARNING = "警告"
        ERROR = "错误"
        CRITICAL = "严重"

    @staticmethod
    def handle_error(error: Exception, error_type: str = None, severity: str = None, 
                    show_message: bool = True, logger_func: Callable[[str], None] = None) -> str:
        """
        统一处理错误
        参数:
            error (Exception): 错误对象
            error_type (str): 错误类型
            severity (str): 错误严重程度
            show_message (bool): 是否显示错误消息
            logger_func (callable): 日志记录函数
        返回:
            str: 格式化的错误信息
        """
        # 确定错误类型
        if error_type is None:
            error_type = ErrorHandler._determine_error_type(error)
        # 确定错误严重程度
        if severity is None:
            severity = ErrorHandler._determine_severity(error)
        # 格式化错误信息
        error_msg = f"[{severity}] {error_type}: {str(error)} (类型: {type(error).__name__})"
        # 获取堆栈跟踪信息
        stack_trace = traceback.format_exc()
        # 记录错误日志
        if logger_func:
            logger_func(error_msg)
            logger_func(f"堆栈跟踪:\n{stack_trace}")
        else:
            # 使用全局logger
            from .logger import logger
            if severity == ErrorHandler.ErrorSeverity.INFO:
                logger.info(error_msg)
            elif severity == ErrorHandler.ErrorSeverity.WARNING:
                logger.warning(error_msg)
            elif severity == ErrorHandler.ErrorSeverity.ERROR:
                logger.error(error_msg)
                logger.error(f"堆栈跟踪:\n{stack_trace}")
            else:
                logger.critical(error_msg)
                logger.critical(f"堆栈跟踪:\n{stack_trace}")
        # 显示错误消息
        if show_message:
            from tkinter import messagebox
            if severity in [ErrorHandler.ErrorSeverity.ERROR, ErrorHandler.ErrorSeverity.CRITICAL]:
                messagebox.showerror("错误", error_msg)
            elif severity == ErrorHandler.ErrorSeverity.WARNING:
                messagebox.showwarning("警告", error_msg)
            else:
                messagebox.showinfo("信息", error_msg)
        return error_msg

    @staticmethod
    def _determine_error_type(error: Exception) -> str:
        """
        自动确定错误类型
        参数:
            error (Exception): 错误对象
        返回:
            str: 错误类型
        """
        error_class = type(error).__name__
        if isinstance(error, (socket.timeout, socket.gaierror, socket.error, 
                              asyncio.TimeoutError, ConnectionRefusedError, OSError)):
            return ErrorHandler.ErrorType.NETWORK
        elif "PJLink" in error_class or "Protocol" in error_class:
            return ErrorHandler.ErrorType.PROTOCOL
        elif "Config" in error_class or "config" in str(error).lower():
            return ErrorHandler.ErrorType.CONFIG
        elif "UI" in error_class or "tkinter" in str(error).lower():
            return ErrorHandler.ErrorType.UI
        else:
            return ErrorHandler.ErrorType.UNKNOWN

    @staticmethod
    def _determine_severity(error: Exception) -> str:
        """
        自动确定错误严重程度
        参数:
            error (Exception): 错误对象
        返回:
            str: 错误严重程度
        """
        error_msg = str(error).lower()
        if any(keyword in error_msg for keyword in ["critical", "fatal", "failed"]):
            return ErrorHandler.ErrorSeverity.CRITICAL
        elif any(keyword in error_msg for keyword in ["error", "exception"]):
            return ErrorHandler.ErrorSeverity.ERROR
        elif any(keyword in error_msg for keyword in ["warning", "alert"]):
            return ErrorHandler.ErrorSeverity.WARNING
        else:
            return ErrorHandler.ErrorSeverity.INFO
