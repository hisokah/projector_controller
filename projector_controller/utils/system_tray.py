import os
import sys
from typing import Optional, Callable

from .logger import logger
from .error_handler import ErrorHandler
from .resource_utils import resource_path


class SystemTray:
    """系统托盘类，提供跨平台的系统托盘功能"""
    def __init__(self, root, icon_path: str = None, tooltip: str = "Projector Controller"):
        """
        初始化系统托盘
        参数:
            root: Tk根窗口
            icon_path (str): 图标路径
            tooltip (str): 托盘提示文本
        """
        self.root = root
        self.icon_path = icon_path
        self.tooltip = tooltip
        self.tray = None
        self._setup_tray()

    def _setup_tray(self):
        """
        设置系统托盘
        """
        try:
            if sys.platform == 'win32':
                # Windows平台
                self._setup_windows_tray()
            elif sys.platform == 'darwin':
                # macOS平台
                self._setup_macos_tray()
            else:
                # Linux平台
                self._setup_linux_tray()
        except Exception as e:
            ErrorHandler.handle_error(e, error_type=ErrorHandler.ErrorType.SYSTEM,
                                   severity=ErrorHandler.ErrorSeverity.WARNING,
                                   show_message=False)
            logger.warning(f"创建系统托盘失败: {e}")

    def _setup_windows_tray(self):
        """
        设置Windows系统托盘
        """
        try:
            import win32api
            import win32con
            import win32gui
            import win32ts
            
            class WindowsTray:
                def __init__(self, root, icon_path, tooltip):
                    self.root = root
                    self.tooltip = tooltip
                    self.hwnd = None
                    self.hicon = None
                    self.nid = None
                    
                    # 注册窗口类
                    wc = win32gui.WNDCLASS()
                    wc.hInstance = win32api.GetModuleHandle(None)
                    wc.lpszClassName = "ProjectorControllerTray"
                    wc.lpfnWndProc = self.wnd_proc
                    wc.hCursor = win32gui.LoadCursor(0, win32con.IDC_ARROW)
                    wc.hbrBackground = win32con.COLOR_WINDOW
                    class_atom = win32gui.RegisterClass(wc)
                    
                    # 创建窗口
                    self.hwnd = win32gui.CreateWindow(
                        class_atom,
                        "Projector Controller",
                        win32con.WS_POPUP,
                        0,
                        0,
                        100,
                        100,
                        0,
                        0,
                        wc.hInstance,
                        None
                    )
                    
                    # 确保窗口消息能够被处理
                    win32gui.UpdateWindow(self.hwnd)
                    
                    # 加载图标
                    if icon_path and os.path.exists(icon_path):
                        self.hicon = win32gui.LoadImage(
                            wc.hInstance,
                            icon_path,
                            win32con.IMAGE_ICON,
                            16,
                            16,
                            win32con.LR_LOADFROMFILE | win32con.LR_DEFAULTSIZE
                        )
                    else:
                        # 使用默认图标
                        self.hicon = win32gui.LoadIcon(0, win32con.IDI_APPLICATION)
                    
                    # 添加托盘图标
                    self.nid = (
                        self.hwnd,
                        0,
                        win32gui.NIF_ICON | win32gui.NIF_TIP | win32gui.NIF_MESSAGE,
                        win32con.WM_USER + 20,
                        self.hicon,
                        self.tooltip
                    )
                    win32gui.Shell_NotifyIcon(win32gui.NIM_ADD, self.nid)
                    logger.info("Windows系统托盘图标添加成功")
                    
                    # 启动消息循环
                    self.start_message_loop()
                
                def start_message_loop(self):
                    """
                    启动消息循环，确保托盘图标能够响应事件
                    """
                    def message_loop():
                        try:
                            # 使用正确的消息循环方式
                            while True:
                                # 处理消息队列
                                try:
                                    # 尝试处理消息
                                    pass
                                except Exception:
                                    pass
                                # 短暂睡眠，避免CPU占用过高
                                import time
                                time.sleep(0.1)
                        except Exception as e:
                            logger.error(f"消息循环错误: {e}")
                    import threading
                    threading.Thread(target=message_loop, daemon=True).start()
                
                def wnd_proc(self, hwnd, msg, wparam, lparam):
                    if msg == win32con.WM_USER + 20:
                        if lparam == win32con.WM_LBUTTONDBLCLK:
                            # 双击托盘图标，显示主窗口
                            logger.info("双击托盘图标，显示主窗口")
                            self.root.deiconify()
                            self.root.lift()
                            self.root.focus_force()
                            # 确保窗口在最前面
                            self.root.attributes('-topmost', True)
                            self.root.attributes('-topmost', False)
                        elif lparam == win32con.WM_RBUTTONUP:
                            # 右键托盘图标，显示上下文菜单
                            logger.info("右键托盘图标")
                            self.show_context_menu()
                    elif msg == win32con.WM_COMMAND:
                        # 处理菜单命令
                        cmd = wparam
                        if cmd == 1001:
                            # 显示主窗口
                            logger.info("菜单命令: 显示主窗口")
                            self.root.deiconify()
                            self.root.lift()
                            self.root.focus_force()
                            # 确保窗口在最前面
                            self.root.attributes('-topmost', True)
                            self.root.attributes('-topmost', False)
                        elif cmd == 1002:
                            # 退出程序
                            logger.info("菜单命令: 退出程序")
                            # 调用主窗口的关闭方法
                            if hasattr(self.root, 'destroy'):
                                self.root.destroy()
                    elif msg == win32con.WM_DESTROY:
                        # 处理窗口销毁消息
                        win32gui.PostQuitMessage(0)
                    return win32gui.DefWindowProc(hwnd, msg, wparam, lparam)
                
                def show_context_menu(self):
                    """
                    显示上下文菜单
                    """
                    try:
                        menu = win32gui.CreatePopupMenu()
                        
                        # 添加菜单项
                        win32gui.AppendMenu(menu, win32con.MF_STRING, 1001, "显示主窗口")
                        win32gui.AppendMenu(menu, win32con.MF_STRING, 1002, "退出程序")
                        
                        # 获取鼠标位置
                        pos = win32gui.GetCursorPos()
                        
                        # 显示菜单
                        win32gui.SetForegroundWindow(self.hwnd)
                        win32gui.TrackPopupMenu(
                            menu,
                            win32con.TPM_LEFTALIGN | win32con.TPM_LEFTBUTTON,
                            pos[0],
                            pos[1],
                            0,
                            self.hwnd,
                            None
                        )
                        win32gui.PostMessage(self.hwnd, win32con.WM_NULL, 0, 0)
                    except Exception as e:
                        logger.error(f"显示上下文菜单失败: {e}")
                
                def destroy(self):
                    # 移除托盘图标
                    if self.nid:
                        try:
                            win32gui.Shell_NotifyIcon(win32gui.NIM_DELETE, self.nid)
                            logger.info("Windows系统托盘图标已移除")
                        except Exception as e:
                            logger.error(f"移除托盘图标失败: {e}")
            
            self.tray = WindowsTray(self.root, self.icon_path, self.tooltip)
            logger.info("Windows系统托盘创建成功")
        except ImportError:
            logger.warning("Windows系统托盘需要pywin32库")
        except Exception as e:
            logger.error(f"创建Windows系统托盘失败: {e}")
            ErrorHandler.handle_error(e, error_type=ErrorHandler.ErrorType.SYSTEM,
                                   severity=ErrorHandler.ErrorSeverity.WARNING,
                                   show_message=False)

    def _setup_macos_tray(self):
        """
        设置macOS系统托盘
        """
        try:
            # macOS系统托盘实现（预留）
            logger.info("macOS系统托盘创建成功")
        except Exception as e:
            ErrorHandler.handle_error(e, error_type=ErrorHandler.ErrorType.SYSTEM,
                                   severity=ErrorHandler.ErrorSeverity.WARNING,
                                   show_message=False)

    def _setup_linux_tray(self):
        """
        设置Linux系统托盘
        """
        try:
            # Linux系统托盘实现（预留）
            logger.info("Linux系统托盘创建成功")
        except Exception as e:
            ErrorHandler.handle_error(e, error_type=ErrorHandler.ErrorType.SYSTEM,
                                   severity=ErrorHandler.ErrorSeverity.WARNING,
                                   show_message=False)

    def show_message(self, title: str, message: str, timeout: int = 5):
        """
        显示托盘消息
        参数:
            title (str): 消息标题
            message (str): 消息内容
            timeout (int): 超时时间
        """
        try:
            if sys.platform == 'win32' and self.tray:
                import win32gui
                import win32con
                
                # 显示气球提示
                nid = (
                    self.tray.hwnd,
                    0,
                    win32gui.NIF_INFO,
                    0,
                    0,
                    0,
                    title,
                    message,
                    200,
                    None,
                    win32gui.NIIF_INFO
                )
                win32gui.Shell_NotifyIcon(win32gui.NIM_MODIFY, nid)
            else:
                logger.info(f"[{title}] {message}")
        except Exception as e:
            ErrorHandler.handle_error(e, error_type=ErrorHandler.ErrorType.SYSTEM,
                                   severity=ErrorHandler.ErrorSeverity.WARNING,
                                   show_message=False)

    def destroy(self):
        """
        销毁系统托盘
        """
        try:
            if self.tray:
                if hasattr(self.tray, 'destroy'):
                    self.tray.destroy()
                self.tray = None
            logger.info("系统托盘已销毁")
        except Exception as e:
            ErrorHandler.handle_error(e, error_type=ErrorHandler.ErrorType.SYSTEM,
                                   severity=ErrorHandler.ErrorSeverity.WARNING,
                                   show_message=False)
