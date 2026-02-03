import json
import os
import sys
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from typing import Dict, Any

from ..core.device_manager import Projector
from ..utils.config_manager import get_config_dir, get_default_config, save_config, load_config, save_thresholds
from ..utils.logger import LOG_MAX_LINES, save_log_config
from ..core.status_monitor import StatusMonitor
from ..utils.font_manager import get_font_manager


class SettingsDialog(tk.Frame):
    """设置对话框"""
    def __init__(self, parent, controller):
        """
        初始化设置对话框
        参数:
            parent: 父窗口
            controller: 控制器对象，用于访问配置和设备管理器
        """
        super().__init__(parent)
        self.parent = parent
        self.controller = controller
        self.config_dir = get_config_dir()
        self.config_file = str(self.config_dir / "config.json")
        
        # 加载配置
        self.config = load_config()
        
        # 初始化开机自动运行变量
        self.autorun_var = tk.BooleanVar(value=self.config.get("autorun", False))
        
        # 初始化命令发送时间间隙和设备反馈等待时间变量
        self.command_interval_var = tk.DoubleVar(value=self.config.get("command_interval", 0.1))
        self.device_timeout_var = tk.IntVar(value=self.config.get("device_timeout", 5))
        
        # 配置字体
        font_manager = get_font_manager()
        font_manager.configure_all_styles()
        
        # 构建UI
        self.build_ui()
    
    def build_ui(self):
        """
        构建UI界面
        """
        # 主框架
        main_frame = ttk.Frame(self, padding=10)
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # 按钮框架（先定义，使用side=tk.BOTTOM确保显示在底部）
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(fill=tk.X, padx=5, pady=5, side=tk.BOTTOM)
        ttk.Button(button_frame, text="保存设置", command=self.save_settings).pack(side=tk.RIGHT, padx=5)
        ttk.Button(button_frame, text="恢复默认", command=self.restore_defaults).pack(side=tk.RIGHT, padx=5)
        
        # 创建标签页
        notebook = ttk.Notebook(main_frame)
        notebook.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # 基本设置标签页（合并日志设置、通知设置和系统设置）
        basic_frame = ttk.Frame(notebook, padding=10)
        notebook.add(basic_frame, text="基本设置")
        self.build_basic_settings(basic_frame)
        
        # 网络与设备标签页（合并网络设置和数据管理）
        network_device_frame = ttk.Frame(notebook, padding=10)
        notebook.add(network_device_frame, text="网络与设备")
        self.build_network_device_settings(network_device_frame)
        
        # 监控与警报标签页（保留阈值设置）
        monitor_frame = ttk.Frame(notebook, padding=10)
        notebook.add(monitor_frame, text="监控与警报")
        self.build_monitor_settings(monitor_frame)
    
    def build_log_settings(self, parent):
        """
        构建日志设置界面
        参数:
            parent: 父窗口
        """
        # 日志最大行数
        log_lines_frame = ttk.Frame(parent)
        log_lines_frame.pack(fill=tk.X, pady=5)
        ttk.Label(log_lines_frame, text="日志最大行数:", width=15).pack(side=tk.LEFT)
        self.log_max_lines_var = tk.IntVar(value=self.config.get("log_max_lines", LOG_MAX_LINES))
        ttk.Spinbox(log_lines_frame, from_=100, to=10000, increment=100, textvariable=self.log_max_lines_var, width=10).pack(side=tk.LEFT, padx=5)
        ttk.Label(log_lines_frame, text="行", width=5).pack(side=tk.LEFT)
        
        # 日志级别
        log_level_frame = ttk.Frame(parent)
        log_level_frame.pack(fill=tk.X, pady=5)
        ttk.Label(log_level_frame, text="日志级别:", width=15).pack(side=tk.LEFT)
        self.log_level_var = tk.StringVar(value=self.config.get("log_level", "INFO"))
        log_levels = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
        ttk.Combobox(log_level_frame, textvariable=self.log_level_var, values=log_levels, width=15).pack(side=tk.LEFT, padx=5)
    
    def build_network_settings(self, parent):
        """
        构建网络设置界面
        参数:
            parent: 父窗口
        """
        # 连接超时时间
        timeout_frame = ttk.Frame(parent)
        timeout_frame.pack(fill=tk.X, pady=5)
        ttk.Label(timeout_frame, text="连接超时时间:", width=15).pack(side=tk.LEFT)
        self.timeout_var = tk.IntVar(value=self.config.get("timeout", 5))
        ttk.Spinbox(timeout_frame, from_=1, to=30, textvariable=self.timeout_var, width=10).pack(side=tk.LEFT, padx=5)
        ttk.Label(timeout_frame, text="秒", width=5).pack(side=tk.LEFT)
        
        # 重试次数
        retry_frame = ttk.Frame(parent)
        retry_frame.pack(fill=tk.X, pady=5)
        ttk.Label(retry_frame, text="重试次数:", width=15).pack(side=tk.LEFT)
        self.retry_var = tk.IntVar(value=self.config.get("retry_count", 3))
        ttk.Spinbox(retry_frame, from_=1, to=10, textvariable=self.retry_var, width=10).pack(side=tk.LEFT, padx=5)
        ttk.Label(retry_frame, text="次", width=5).pack(side=tk.LEFT)
        
        # 命令发送时间间隙
        interval_frame = ttk.Frame(parent)
        interval_frame.pack(fill=tk.X, pady=5)
        ttk.Label(interval_frame, text="命令发送间隙:", width=15).pack(side=tk.LEFT)
        ttk.Spinbox(interval_frame, from_=0.05, to=2.0, increment=0.05, textvariable=self.command_interval_var, width=10).pack(side=tk.LEFT, padx=5)
        ttk.Label(interval_frame, text="秒", width=5).pack(side=tk.LEFT)
        ttk.Label(interval_frame, text="(连续发送命令的时间间隔)", font=('Arial', 9, 'italic')).pack(side=tk.LEFT, padx=10)
        
        # 设备反馈等待时间
        device_timeout_frame = ttk.Frame(parent)
        device_timeout_frame.pack(fill=tk.X, pady=5)
        ttk.Label(device_timeout_frame, text="设备响应超时:", width=15).pack(side=tk.LEFT)
        ttk.Spinbox(device_timeout_frame, from_=1, to=30, textvariable=self.device_timeout_var, width=10).pack(side=tk.LEFT, padx=5)
        ttk.Label(device_timeout_frame, text="秒", width=5).pack(side=tk.LEFT)
        ttk.Label(device_timeout_frame, text="(等待设备响应的超时时间)", font=('Arial', 9, 'italic')).pack(side=tk.LEFT, padx=10)
        
        # 端口扫描线程数
        thread_frame = ttk.Frame(parent)
        thread_frame.pack(fill=tk.X, pady=5)
        ttk.Label(thread_frame, text="扫描线程数:", width=15).pack(side=tk.LEFT)
        self.scan_threads_var = tk.IntVar(value=self.config.get("scan_threads", 20))
        ttk.Spinbox(thread_frame, from_=1, to=100, textvariable=self.scan_threads_var, width=10).pack(side=tk.LEFT, padx=5)
        ttk.Label(thread_frame, text="线程", width=5).pack(side=tk.LEFT)
    
    def build_data_settings(self, parent):
        """
        构建数据管理界面
        参数:
            parent: 父窗口
        """
        # 导入设备列表
        import_frame = ttk.Frame(parent)
        import_frame.pack(fill=tk.X, pady=5)
        ttk.Label(import_frame, text="设备列表:", width=15).pack(side=tk.LEFT)
        ttk.Button(import_frame, text="导入", command=self.import_devices).pack(side=tk.LEFT, padx=5)
        ttk.Button(import_frame, text="导出", command=self.export_devices).pack(side=tk.LEFT, padx=5)
        
        # 配置文件
        config_frame = ttk.Frame(parent)
        config_frame.pack(fill=tk.X, pady=5)
        ttk.Label(config_frame, text="配置文件:", width=15).pack(side=tk.LEFT)
        ttk.Button(config_frame, text="打开配置目录", command=self.open_config_dir).pack(side=tk.LEFT, padx=5)
    
    def build_notify_settings(self, parent):
        """
        构建通知设置界面
        参数:
            parent: 父窗口
        """
        # 状态检查间隔
        check_interval_frame = ttk.Frame(parent)
        check_interval_frame.pack(fill=tk.X, pady=5)
        ttk.Label(check_interval_frame, text="状态检查间隔:", width=15).pack(side=tk.LEFT)
        self.check_interval_var = tk.IntVar(value=self.config.get("check_interval", 60))
        ttk.Spinbox(check_interval_frame, from_=10, to=3600, increment=10, textvariable=self.check_interval_var, width=10).pack(side=tk.LEFT, padx=5)
        ttk.Label(check_interval_frame, text="秒", width=5).pack(side=tk.LEFT)
        
        # 通知开关
        notify_enable_frame = ttk.Frame(parent)
        notify_enable_frame.pack(fill=tk.X, pady=5)
        ttk.Label(notify_enable_frame, text="启用通知:", width=15).pack(side=tk.LEFT)
        self.notify_enable_var = tk.BooleanVar(value=self.config.get("notify_enable", True))
        ttk.Checkbutton(notify_enable_frame, variable=self.notify_enable_var).pack(side=tk.LEFT, padx=5)
    
    def build_threshold_settings(self, parent):
        """
        构建阈值设置界面
        参数:
            parent: 父窗口
        """
        # 获取当前阈值配置
        thresholds = self.config.get("thresholds", StatusMonitor.DEFAULT_THRESHOLDS)
        
        # 连续错误阈值
        error_threshold_frame = ttk.Frame(parent)
        error_threshold_frame.pack(fill=tk.X, pady=5)
        ttk.Label(error_threshold_frame, text="连续错误阈值:", width=15).pack(side=tk.LEFT)
        self.error_threshold_var = tk.IntVar(value=thresholds.get("consecutive_errors", 3))
        ttk.Spinbox(error_threshold_frame, from_=1, to=20, textvariable=self.error_threshold_var, width=10).pack(side=tk.LEFT, padx=5)
        ttk.Label(error_threshold_frame, text="次", width=5).pack(side=tk.LEFT)
        ttk.Label(error_threshold_frame, text="(达到阈值将触发警报)", font=('Arial', 9, 'italic')).pack(side=tk.LEFT, padx=10)
        
        # 响应时间阈值
        response_threshold_frame = ttk.Frame(parent)
        response_threshold_frame.pack(fill=tk.X, pady=5)
        ttk.Label(response_threshold_frame, text="响应时间阈值:", width=15).pack(side=tk.LEFT)
        self.response_threshold_var = tk.DoubleVar(value=thresholds.get("response_time", 3.0))
        ttk.Spinbox(response_threshold_frame, from_=0.5, to=30.0, increment=0.5, textvariable=self.response_threshold_var, width=10).pack(side=tk.LEFT, padx=5)
        ttk.Label(response_threshold_frame, text="秒", width=5).pack(side=tk.LEFT)
        ttk.Label(response_threshold_frame, text="(超过阈值将触发警报)", font=('Arial', 9, 'italic')).pack(side=tk.LEFT, padx=10)
        
        # 光源时长阈值
        lamp_hours_threshold_frame = ttk.Frame(parent)
        lamp_hours_threshold_frame.pack(fill=tk.X, pady=5)
        ttk.Label(lamp_hours_threshold_frame, text="光源时长阈值:", width=15).pack(side=tk.LEFT)
        self.lamp_hours_threshold_var = tk.IntVar(value=thresholds.get("lamp_hours", 2000))
        ttk.Spinbox(lamp_hours_threshold_frame, from_=100, to=20000, increment=100, textvariable=self.lamp_hours_threshold_var, width=10).pack(side=tk.LEFT, padx=5)
        ttk.Label(lamp_hours_threshold_frame, text="小时", width=5).pack(side=tk.LEFT)
        ttk.Label(lamp_hours_threshold_frame, text="(达到阈值将触发警报)", font=('Arial', 9, 'italic')).pack(side=tk.LEFT, padx=10)
        
        # 滤网时长阈值
        filter_hours_threshold_frame = ttk.Frame(parent)
        filter_hours_threshold_frame.pack(fill=tk.X, pady=5)
        ttk.Label(filter_hours_threshold_frame, text="滤网时长阈值:", width=15).pack(side=tk.LEFT)
        self.filter_hours_threshold_var = tk.IntVar(value=thresholds.get("filter_hours", 500))
        ttk.Spinbox(filter_hours_threshold_frame, from_=100, to=10000, increment=50, textvariable=self.filter_hours_threshold_var, width=10).pack(side=tk.LEFT, padx=5)
        ttk.Label(filter_hours_threshold_frame, text="小时", width=5).pack(side=tk.LEFT)
        ttk.Label(filter_hours_threshold_frame, text="(达到阈值将触发警报)", font=('Arial', 9, 'italic')).pack(side=tk.LEFT, padx=10)
    
    def save_settings(self):
        """
        保存设置
        """
        # 更新配置
        self.config["log_max_lines"] = self.log_max_lines_var.get()
        self.config["log_level"] = self.log_level_var.get()
        self.config["timeout"] = self.timeout_var.get()
        self.config["retry_count"] = self.retry_var.get()
        self.config["scan_threads"] = self.scan_threads_var.get()
        self.config["check_interval"] = self.check_interval_var.get()
        self.config["notify_enable"] = self.notify_enable_var.get()
        self.config["autorun"] = self.autorun_var.get()
        self.config["command_interval"] = self.command_interval_var.get()
        self.config["device_timeout"] = self.device_timeout_var.get()
        
        # 设置开机自动运行
        if self.autorun_var.get():
            self.set_autorun(True)
        else:
            self.set_autorun(False)
        
        # 更新阈值配置
        thresholds = {
            "consecutive_errors": self.error_threshold_var.get(),
            "response_time": self.response_threshold_var.get(),
            "lamp_hours": self.lamp_hours_threshold_var.get(),
            "filter_hours": self.filter_hours_threshold_var.get()
        }
        self.config["thresholds"] = thresholds
        
        # 保存配置
        save_config(self.config)
        
        # 保存阈值配置
        save_thresholds(thresholds)
        
        # 热重载阈值
        from ..core.status_monitor import StatusMonitor
        status_monitor = StatusMonitor()
        status_monitor.load_thresholds()
        
        # 保存日志配置
        save_log_config({
            "max_lines": self.log_max_lines_var.get(),
            "log_level": self.log_level_var.get()
        })
        
        # 显示成功消息
        messagebox.showinfo("成功", "设置已保存")
    
    def restore_defaults(self):
        """
        恢复默认设置
        """
        if messagebox.askyesno("确认", "确定要恢复默认设置吗？"):
            # 加载默认配置
            default_config = get_default_config()
            self.config = default_config
            
            # 更新UI
            self.log_max_lines_var.set(default_config.get("log_max_lines", LOG_MAX_LINES))
            self.log_level_var.set(default_config.get("log_level", "INFO"))
            self.timeout_var.set(default_config.get("timeout", 5))
            self.retry_var.set(default_config.get("retry_count", 3))
            self.scan_threads_var.set(default_config.get("scan_threads", 20))
            self.check_interval_var.set(default_config.get("check_interval", 60))
            self.notify_enable_var.set(default_config.get("notify_enable", True))
            self.autorun_var.set(default_config.get("autorun", False))
            self.command_interval_var.set(default_config.get("command_interval", 0.1))
            self.device_timeout_var.set(default_config.get("device_timeout", 5))
            
            # 更新阈值设置
            thresholds = default_config.get("thresholds", StatusMonitor.DEFAULT_THRESHOLDS)
            self.error_threshold_var.set(thresholds.get("consecutive_errors", 3))
            self.response_threshold_var.set(thresholds.get("response_time", 3.0))
            self.lamp_hours_threshold_var.set(thresholds.get("lamp_hours", 2000))
            self.filter_hours_threshold_var.set(thresholds.get("filter_hours", 500))
            
            # 保存配置
            save_config(default_config)
            
            # 显示成功消息
            messagebox.showinfo("成功", "已恢复默认设置")
    
    def import_devices(self):
        """
        导入设备列表
        """
        # 打开文件选择对话框
        file_path = filedialog.askopenfilename(
            title="导入设备列表",
            filetypes=[("JSON文件", "*.json"), ("所有文件", "*.*")]
        )
        
        if not file_path:
            return
        
        try:
            # 读取文件
            with open(file_path, "r", encoding="utf-8") as f:
                devices_data = json.load(f)
            
            # 验证数据格式
            if not isinstance(devices_data, list):
                raise ValueError("数据格式不正确，应为设备列表")
            
            # 清空现有设备
            self.controller.device_manager.clear_projectors()
            
            # 添加新设备
            for device_data in devices_data:
                if isinstance(device_data, dict) and "name" in device_data and "ip" in device_data:
                        projector = Projector(device_data["name"], device_data["ip"], device_data.get("password", ""))
                        if projector:
                            self.controller.device_manager.add_projector(projector)
            
            # 保存设备列表
            self.controller.save_projectors()
            
            # 刷新设备列表
            self.controller.fill_projector_tree()
            
            messagebox.showinfo("成功", f"已导入 {len(devices_data)} 台设备")
        except Exception as e:
            messagebox.showerror("错误", f"导入设备失败: {e}")
    
    def export_devices(self):
        """
        导出设备列表
        """
        # 打开文件保存对话框
        file_path = filedialog.asksaveasfilename(
            title="导出设备列表",
            defaultextension=".json",
            filetypes=[("JSON文件", "*.json"), ("所有文件", "*.*")]
        )
        
        if not file_path:
            return
        
        try:
            # 获取设备列表
            devices_data = self.controller.device_manager.to_dict_list()
            
            # 写入文件
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(devices_data, f, ensure_ascii=False, indent=2)
            
            messagebox.showinfo("成功", f"已导出 {len(devices_data)} 台设备")
        except Exception as e:
            messagebox.showerror("错误", f"导出设备失败: {e}")
    
    def build_system_settings(self, parent):
        """
        构建系统设置界面
        参数:
            parent: 父窗口
        """
        # 开机自动运行选项
        autorun_frame = ttk.Frame(parent)
        autorun_frame.pack(fill=tk.X, pady=5)
        ttk.Label(autorun_frame, text="开机自动运行:", width=15).pack(side=tk.LEFT)
        ttk.Checkbutton(autorun_frame, variable=self.autorun_var).pack(side=tk.LEFT, padx=5)
        ttk.Label(autorun_frame, text="（开机时自动以托盘状态运行）", font=('Arial', 9, 'italic')).pack(side=tk.LEFT, padx=10)

    def set_autorun(self, enable):
        """
        设置开机自动运行
        参数:
            enable: 是否启用开机自动运行
        """
        import os
        import sys
        import platform
        
        try:
            if platform.system() == "Windows":
                # Windows系统实现
                self._set_autorun_windows(enable)
            elif platform.system() == "Darwin":
                # macOS系统实现
                self._set_autorun_macos(enable)
            elif platform.system() == "Linux":
                # Linux系统实现
                self._set_autorun_linux(enable)
        except Exception as e:
            messagebox.showerror("错误", f"设置开机自动运行失败: {e}")

    def _set_autorun_windows(self, enable):
        """
        Windows系统设置开机自动运行
        参数:
            enable: 是否启用开机自动运行
        """
        import winreg
        import os
        
        try:
            # 获取程序路径
            exe_path = os.path.abspath(sys.executable)
            if not exe_path.endswith(".exe"):
                # 如果是脚本运行，使用pythonw.exe运行脚本
                pythonw_path = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
                if os.path.exists(pythonw_path):
                    script_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "run.py"))
                    exe_path = f'"{pythonw_path}" "{script_path}"'
            
            # 打开注册表
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Run",
                0,
                winreg.KEY_SET_VALUE
            )
            
            if enable:
                # 设置开机自动运行
                winreg.SetValueEx(key, "Projector Controller", 0, winreg.REG_SZ, exe_path)
            else:
                # 移除开机自动运行
                try:
                    winreg.DeleteValue(key, "Projector Controller")
                except FileNotFoundError:
                    pass
            
            winreg.CloseKey(key)
        except Exception as e:
            raise Exception(f"Windows 开机自动运行设置失败: {e}")

    def _set_autorun_macos(self, enable):
        """
        macOS系统设置开机自动运行
        参数:
            enable: 是否启用开机自动运行
        """
        import os
        import plistlib
        
        try:
            # LaunchAgent 配置文件路径
            launch_agent_dir = os.path.expanduser("~/Library/LaunchAgents")
            plist_path = os.path.join(launch_agent_dir, "com.projectorcontroller.plist")
            
            if enable:
                # 创建 LaunchAgent 配置
                plist_data = {
                    "Label": "com.projectorcontroller",
                    "ProgramArguments": [sys.executable, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "run.py"))],
                    "RunAtLoad": True,
                    "KeepAlive": False,
                    "StandardOutPath": os.path.expanduser("~/Library/Logs/ProjectorController.log"),
                    "StandardErrorPath": os.path.expanduser("~/Library/Logs/ProjectorController.log")
                }
                
                # 确保目录存在
                os.makedirs(launch_agent_dir, exist_ok=True)
                
                # 写入配置文件
                with open(plist_path, 'wb') as f:
                    plistlib.dump(plist_data, f)
            else:
                # 删除配置文件
                if os.path.exists(plist_path):
                    os.remove(plist_path)
        except Exception as e:
            raise Exception(f"macOS 开机自动运行设置失败: {e}")

    def _set_autorun_linux(self, enable):
        """
        Linux系统设置开机自动运行
        参数:
            enable: 是否启用开机自动运行
        """
        import os
        
        try:
            # 自动启动目录
            autostart_dir = os.path.expanduser("~/.config/autostart")
            desktop_file = os.path.join(autostart_dir, "projector-controller.desktop")
            
            if enable:
                # 创建 desktop 文件
                desktop_content = f"""
[Desktop Entry]
Type=Application
Name=Projector Controller
Exec={sys.executable} {os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "run.py"))}
Hidden=false
NoDisplay=false
X-GNOME-Autostart-enabled=true
Comment=Projector Controller
"""
                
                # 确保目录存在
                os.makedirs(autostart_dir, exist_ok=True)
                
                # 写入文件
                with open(desktop_file, 'w') as f:
                    f.write(desktop_content)
                
                # 设置执行权限
                os.chmod(desktop_file, 0o755)
            else:
                # 删除文件
                if os.path.exists(desktop_file):
                    os.remove(desktop_file)
        except Exception as e:
            raise Exception(f"Linux 开机自动运行设置失败: {e}")

    def open_config_dir(self):
        """
        打开配置目录
        """
        try:
            # 使用os.startfile打开目录
            os.startfile(self.config_dir)
        except Exception as e:
            messagebox.showerror("错误", f"打开配置目录失败: {e}")
    
    def build_basic_settings(self, parent):
        """
        构建基本设置界面（合并日志设置、通知设置和系统设置）
        参数:
            parent: 父窗口
        """
        # 日志设置区域
        log_group = ttk.LabelFrame(parent, text="日志设置", padding=10)
        log_group.pack(fill=tk.X, pady=5)
        
        # 日志最大行数
        log_lines_frame = ttk.Frame(log_group)
        log_lines_frame.pack(fill=tk.X, pady=5)
        ttk.Label(log_lines_frame, text="日志最大行数:", width=15).pack(side=tk.LEFT)
        self.log_max_lines_var = tk.IntVar(value=self.config.get("log_max_lines", LOG_MAX_LINES))
        ttk.Spinbox(log_lines_frame, from_=100, to=10000, increment=100, textvariable=self.log_max_lines_var, width=10).pack(side=tk.LEFT, padx=5)
        ttk.Label(log_lines_frame, text="行", width=5).pack(side=tk.LEFT)
        
        # 日志级别
        log_level_frame = ttk.Frame(log_group)
        log_level_frame.pack(fill=tk.X, pady=5)
        ttk.Label(log_level_frame, text="日志级别:", width=15).pack(side=tk.LEFT)
        self.log_level_var = tk.StringVar(value=self.config.get("log_level", "INFO"))
        log_levels = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
        ttk.Combobox(log_level_frame, textvariable=self.log_level_var, values=log_levels, width=15).pack(side=tk.LEFT, padx=5)
        
        # 通知设置区域
        notify_group = ttk.LabelFrame(parent, text="通知设置", padding=10)
        notify_group.pack(fill=tk.X, pady=5)
        
        # 状态检查间隔
        check_interval_frame = ttk.Frame(notify_group)
        check_interval_frame.pack(fill=tk.X, pady=5)
        ttk.Label(check_interval_frame, text="状态检查间隔:", width=15).pack(side=tk.LEFT)
        self.check_interval_var = tk.IntVar(value=self.config.get("check_interval", 60))
        ttk.Spinbox(check_interval_frame, from_=10, to=3600, increment=10, textvariable=self.check_interval_var, width=10).pack(side=tk.LEFT, padx=5)
        ttk.Label(check_interval_frame, text="秒", width=5).pack(side=tk.LEFT)
        
        # 通知开关
        notify_enable_frame = ttk.Frame(notify_group)
        notify_enable_frame.pack(fill=tk.X, pady=5)
        ttk.Label(notify_enable_frame, text="启用通知:", width=15).pack(side=tk.LEFT)
        self.notify_enable_var = tk.BooleanVar(value=self.config.get("notify_enable", True))
        ttk.Checkbutton(notify_enable_frame, variable=self.notify_enable_var).pack(side=tk.LEFT, padx=5)
        
        # 系统设置区域
        system_group = ttk.LabelFrame(parent, text="系统设置", padding=10)
        system_group.pack(fill=tk.X, pady=5)
        
        # 开机自动运行选项
        autorun_frame = ttk.Frame(system_group)
        autorun_frame.pack(fill=tk.X, pady=5)
        ttk.Label(autorun_frame, text="开机自动运行:", width=15).pack(side=tk.LEFT)
        ttk.Checkbutton(autorun_frame, variable=self.autorun_var).pack(side=tk.LEFT, padx=5)
        ttk.Label(autorun_frame, text="（开机时自动以托盘状态运行）", font=('Arial', 9, 'italic')).pack(side=tk.LEFT, padx=10)
    
    def build_network_device_settings(self, parent):
        """
        构建网络与设备设置界面（合并网络设置和数据管理）
        参数:
            parent: 父窗口
        """
        # 网络设置区域
        network_group = ttk.LabelFrame(parent, text="网络设置", padding=10)
        network_group.pack(fill=tk.X, pady=5)
        
        # 连接超时时间
        timeout_frame = ttk.Frame(network_group)
        timeout_frame.pack(fill=tk.X, pady=5)
        ttk.Label(timeout_frame, text="连接超时时间:", width=15).pack(side=tk.LEFT)
        self.timeout_var = tk.IntVar(value=self.config.get("timeout", 5))
        ttk.Spinbox(timeout_frame, from_=1, to=30, textvariable=self.timeout_var, width=10).pack(side=tk.LEFT, padx=5)
        ttk.Label(timeout_frame, text="秒", width=5).pack(side=tk.LEFT)
        
        # 重试次数
        retry_frame = ttk.Frame(network_group)
        retry_frame.pack(fill=tk.X, pady=5)
        ttk.Label(retry_frame, text="重试次数:", width=15).pack(side=tk.LEFT)
        self.retry_var = tk.IntVar(value=self.config.get("retry_count", 3))
        ttk.Spinbox(retry_frame, from_=1, to=10, textvariable=self.retry_var, width=10).pack(side=tk.LEFT, padx=5)
        ttk.Label(retry_frame, text="次", width=5).pack(side=tk.LEFT)
        
        # 命令发送时间间隙
        interval_frame = ttk.Frame(network_group)
        interval_frame.pack(fill=tk.X, pady=5)
        ttk.Label(interval_frame, text="命令发送间隙:", width=15).pack(side=tk.LEFT)
        ttk.Spinbox(interval_frame, from_=0.05, to=2.0, increment=0.05, textvariable=self.command_interval_var, width=10).pack(side=tk.LEFT, padx=5)
        ttk.Label(interval_frame, text="秒", width=5).pack(side=tk.LEFT)
        ttk.Label(interval_frame, text="(连续发送命令的时间间隔)", font=('Arial', 9, 'italic')).pack(side=tk.LEFT, padx=10)
        
        # 设备反馈等待时间
        device_timeout_frame = ttk.Frame(network_group)
        device_timeout_frame.pack(fill=tk.X, pady=5)
        ttk.Label(device_timeout_frame, text="设备响应超时:", width=15).pack(side=tk.LEFT)
        ttk.Spinbox(device_timeout_frame, from_=1, to=30, textvariable=self.device_timeout_var, width=10).pack(side=tk.LEFT, padx=5)
        ttk.Label(device_timeout_frame, text="秒", width=5).pack(side=tk.LEFT)
        ttk.Label(device_timeout_frame, text="(等待设备响应的超时时间)", font=('Arial', 9, 'italic')).pack(side=tk.LEFT, padx=10)
        
        # 端口扫描线程数
        thread_frame = ttk.Frame(network_group)
        thread_frame.pack(fill=tk.X, pady=5)
        ttk.Label(thread_frame, text="扫描线程数:", width=15).pack(side=tk.LEFT)
        self.scan_threads_var = tk.IntVar(value=self.config.get("scan_threads", 20))
        ttk.Spinbox(thread_frame, from_=1, to=100, textvariable=self.scan_threads_var, width=10).pack(side=tk.LEFT, padx=5)
        ttk.Label(thread_frame, text="线程", width=5).pack(side=tk.LEFT)
        
        # 数据管理区域
        data_group = ttk.LabelFrame(parent, text="数据管理", padding=10)
        data_group.pack(fill=tk.X, pady=5)
        
        # 导入设备列表
        import_frame = ttk.Frame(data_group)
        import_frame.pack(fill=tk.X, pady=5)
        ttk.Label(import_frame, text="设备列表:", width=15).pack(side=tk.LEFT)
        ttk.Button(import_frame, text="导入", command=self.import_devices).pack(side=tk.LEFT, padx=5)
        ttk.Button(import_frame, text="导出", command=self.export_devices).pack(side=tk.LEFT, padx=5)
        
        # 配置文件
        config_frame = ttk.Frame(data_group)
        config_frame.pack(fill=tk.X, pady=5)
        ttk.Label(config_frame, text="配置文件:", width=15).pack(side=tk.LEFT)
        ttk.Button(config_frame, text="打开配置目录", command=self.open_config_dir).pack(side=tk.LEFT, padx=5)
    
    def build_monitor_settings(self, parent):
        """
        构建监控与警报设置界面（保留阈值设置）
        参数:
            parent: 父窗口
        """
        # 阈值设置区域
        threshold_group = ttk.LabelFrame(parent, text="警报阈值设置", padding=10)
        threshold_group.pack(fill=tk.X, pady=5)
        
        # 获取当前阈值配置
        thresholds = self.config.get("thresholds", StatusMonitor.DEFAULT_THRESHOLDS)
        
        # 连续错误阈值
        error_threshold_frame = ttk.Frame(threshold_group)
        error_threshold_frame.pack(fill=tk.X, pady=5)
        ttk.Label(error_threshold_frame, text="连续错误阈值:", width=15).pack(side=tk.LEFT)
        self.error_threshold_var = tk.IntVar(value=thresholds.get("consecutive_errors", 3))
        ttk.Spinbox(error_threshold_frame, from_=1, to=20, textvariable=self.error_threshold_var, width=10).pack(side=tk.LEFT, padx=5)
        ttk.Label(error_threshold_frame, text="次", width=5).pack(side=tk.LEFT)
        ttk.Label(error_threshold_frame, text="(达到阈值将触发警报)", font=('Arial', 9, 'italic')).pack(side=tk.LEFT, padx=10)
        
        # 响应时间阈值
        response_threshold_frame = ttk.Frame(threshold_group)
        response_threshold_frame.pack(fill=tk.X, pady=5)
        ttk.Label(response_threshold_frame, text="响应时间阈值:", width=15).pack(side=tk.LEFT)
        self.response_threshold_var = tk.DoubleVar(value=thresholds.get("response_time", 3.0))
        ttk.Spinbox(response_threshold_frame, from_=0.5, to=30.0, increment=0.5, textvariable=self.response_threshold_var, width=10).pack(side=tk.LEFT, padx=5)
        ttk.Label(response_threshold_frame, text="秒", width=5).pack(side=tk.LEFT)
        ttk.Label(response_threshold_frame, text="(超过阈值将触发警报)", font=('Arial', 9, 'italic')).pack(side=tk.LEFT, padx=10)
        
        # 光源时长阈值
        lamp_hours_threshold_frame = ttk.Frame(threshold_group)
        lamp_hours_threshold_frame.pack(fill=tk.X, pady=5)
        ttk.Label(lamp_hours_threshold_frame, text="光源时长阈值:", width=15).pack(side=tk.LEFT)
        self.lamp_hours_threshold_var = tk.IntVar(value=thresholds.get("lamp_hours", 2000))
        ttk.Spinbox(lamp_hours_threshold_frame, from_=100, to=20000, increment=100, textvariable=self.lamp_hours_threshold_var, width=10).pack(side=tk.LEFT, padx=5)
        ttk.Label(lamp_hours_threshold_frame, text="小时", width=5).pack(side=tk.LEFT)
        ttk.Label(lamp_hours_threshold_frame, text="(达到阈值将触发警报)", font=('Arial', 9, 'italic')).pack(side=tk.LEFT, padx=10)
        
        # 滤网时长阈值
        filter_hours_threshold_frame = ttk.Frame(threshold_group)
        filter_hours_threshold_frame.pack(fill=tk.X, pady=5)
        ttk.Label(filter_hours_threshold_frame, text="滤网时长阈值:", width=15).pack(side=tk.LEFT)
        self.filter_hours_threshold_var = tk.IntVar(value=thresholds.get("filter_hours", 500))
        ttk.Spinbox(filter_hours_threshold_frame, from_=100, to=10000, increment=50, textvariable=self.filter_hours_threshold_var, width=10).pack(side=tk.LEFT, padx=5)
        ttk.Label(filter_hours_threshold_frame, text="小时", width=5).pack(side=tk.LEFT)
        ttk.Label(filter_hours_threshold_frame, text="(达到阈值将触发警报)", font=('Arial', 9, 'italic')).pack(side=tk.LEFT, padx=10)
