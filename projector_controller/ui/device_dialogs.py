import tkinter as tk
from tkinter import ttk, messagebox
from typing import Dict, Optional, Any

from ..utils.font_manager import get_font_manager


class BaseProjectorDialog(tk.Toplevel):
    """设备对话框基类"""
    def __init__(self, parent, title: str, width: int = 400, height: int = 200):
        """
        初始化设备对话框
        参数:
            parent: 父窗口
            title: 对话框标题
            width: 对话框宽度
            height: 对话框高度
        """
        super().__init__(parent)
        self.parent = parent
        self.title(title)
        self.geometry(f"{width}x{height}")
        self.resizable(False, False)
        self.result = None
        self.width = width
        self.height = height
        
        # 居中显示
        self.center_window()
        
        # 配置字体
        font_manager = get_font_manager()
        font_manager.configure_all_styles()
        
        # 构建UI
        self.build_ui()
        
        # 设置模态窗口
        self.transient(parent)
        self.grab_set()
    
    def center_window(self):
        """
        居中显示窗口
        """
        # 获取父窗口位置
        parent_x = self.parent.winfo_rootx()
        parent_y = self.parent.winfo_rooty()
        parent_width = self.parent.winfo_width()
        parent_height = self.parent.winfo_height()
        
        # 计算对话框位置
        x = parent_x + (parent_width - self.width) // 2
        y = parent_y + (parent_height - self.height) // 2
        
        # 设置位置
        self.geometry(f"{self.width}x{self.height}+{x}+{y}")
    
    def build_ui(self):
        """
        构建UI界面
        """
        # 主框架
        main_frame = ttk.Frame(self, padding=20)
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # 按钮框架（先定义，使用side=tk.BOTTOM确保显示在底部）
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(fill=tk.X, pady=10, side=tk.BOTTOM)
        
        # 右侧按钮容器
        right_buttons = ttk.Frame(button_frame)
        right_buttons.pack(side=tk.RIGHT, padx=5)
        
        # 确定按钮
        ttk.Button(right_buttons, text="确定", command=self.on_ok).pack(side=tk.LEFT, padx=5)
        
        # 取消按钮
        ttk.Button(right_buttons, text="取消", command=self.on_cancel).pack(side=tk.LEFT, padx=5)
        
        # 设备名称
        name_frame = ttk.Frame(main_frame)
        name_frame.pack(fill=tk.X, pady=5)
        ttk.Label(name_frame, text="设备名称:", width=10).pack(side=tk.LEFT)
        self.name_var = tk.StringVar()
        ttk.Entry(name_frame, textvariable=self.name_var, width=30).pack(side=tk.LEFT, fill=tk.X, expand=True)
        
        # IP地址
        ip_frame = ttk.Frame(main_frame)
        ip_frame.pack(fill=tk.X, pady=5)
        ttk.Label(ip_frame, text="IP地址:", width=10).pack(side=tk.LEFT)
        self.ip_var = tk.StringVar()
        ttk.Entry(ip_frame, textvariable=self.ip_var, width=30).pack(side=tk.LEFT, fill=tk.X, expand=True)
        
        # 密码
        password_frame = ttk.Frame(main_frame)
        password_frame.pack(fill=tk.X, pady=5)
        ttk.Label(password_frame, text="密码:", width=10).pack(side=tk.LEFT)
        self.password_var = tk.StringVar()
        ttk.Entry(password_frame, textvariable=self.password_var, width=30, show="*").pack(side=tk.LEFT, fill=tk.X, expand=True)
    
    def on_ok(self):
        """
        确定按钮点击事件
        """
        # 获取输入值
        name = self.name_var.get().strip()
        ip = self.ip_var.get().strip()
        password = self.password_var.get()
        
        # 验证输入
        if not name:
            messagebox.showerror("错误", "请输入设备名称")
            return
        
        if not ip:
            messagebox.showerror("错误", "请输入IP地址")
            return
        
        # 验证IP地址格式
        if not self.validate_ip(ip):
            messagebox.showerror("错误", "IP地址格式不正确")
            return
        
        # 设置结果
        self.result = {
            "name": name,
            "ip": ip,
            "password": password
        }
        
        # 关闭对话框
        self.destroy()
    
    def on_cancel(self):
        """
        取消按钮点击事件
        """
        # 设置结果为None
        self.result = None
        
        # 关闭对话框
        self.destroy()
    
    def validate_ip(self, ip):
        """
        验证IP地址格式
        参数:
            ip: IP地址字符串
        返回:
            bool: IP地址格式是否正确
        """
        parts = ip.split(".")
        if len(parts) != 4:
            return False
        
        for part in parts:
            if not part.isdigit():
                return False
            num = int(part)
            if num < 0 or num > 255:
                return False
        
        return True


class AddProjectorDialog(BaseProjectorDialog):
    """添加设备对话框"""
    def __init__(self, parent):
        """
        初始化添加设备对话框
        参数:
            parent: 父窗口
        """
        super().__init__(parent, "添加设备")


class EditProjectorDialog(BaseProjectorDialog):
    """编辑设备对话框"""
    def __init__(self, parent, projector):
        """
        初始化编辑设备对话框
        参数:
            parent: 父窗口
            projector: 要编辑的Projector对象
        """
        super().__init__(parent, "编辑设备")
        self.projector = projector
        # 设置初始值
        self.name_var.set(projector.name)
        self.ip_var.set(projector.ip)
        self.password_var.set(projector.password)
