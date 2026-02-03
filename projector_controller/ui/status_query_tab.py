import tkinter as tk
from tkinter import ttk, messagebox
from typing import Dict, Optional
import re
import threading

from ..core.pjlink_protocol import PJLinkClient
from ..utils.font_manager import get_font_manager


class StatusQueryTab:
    """状态查询标签页类"""
    def __init__(self, parent, main_app):
        """
        初始化状态查询标签页
        参数:
            parent: 父窗口
            main_app: 主应用实例
        """
        self.parent = parent
        self.main_app = main_app
        self.font_manager = get_font_manager()
        self.create_widgets()
    
    def create_widgets(self):
        """
        创建标签页控件
        """
        # 主框架
        main_frame = ttk.Frame(self.parent, padding=10)
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # 设备信息输入区域
        input_frame = ttk.LabelFrame(main_frame, text="📡 设备信息", padding=10)
        input_frame.pack(fill=tk.X, padx=5, pady=5)
        
        # IP地址输入
        ip_frame = ttk.Frame(input_frame)
        ip_frame.pack(fill=tk.X, pady=5)
        
        ttk.Label(ip_frame, text="IP地址:", width=10).pack(side=tk.LEFT, padx=5)
        self.ip_entry = ttk.Entry(ip_frame, width=30)
        self.ip_entry.pack(side=tk.LEFT, padx=5, fill=tk.X, expand=True)
        self.ip_entry.insert(0, "192.168.1.100")  # 默认值
        
        # 密码输入
        password_frame = ttk.Frame(input_frame)
        password_frame.pack(fill=tk.X, pady=5)
        
        ttk.Label(password_frame, text="密码:", width=10).pack(side=tk.LEFT, padx=5)
        self.password_entry = ttk.Entry(password_frame, width=30, show="*")
        self.password_entry.pack(side=tk.LEFT, padx=5, fill=tk.X, expand=True)
        
        # 操作按钮
        button_frame = ttk.Frame(input_frame)
        button_frame.pack(fill=tk.X, pady=5)
        
        self.query_button = ttk.Button(button_frame, text="🔍 查询状态", command=self.query_status)
        self.query_button.pack(side=tk.LEFT, padx=5)
        
        self.clear_button = ttk.Button(button_frame, text="🗑 清空", command=self.clear_status)
        self.clear_button.pack(side=tk.LEFT, padx=5)
        
        # 状态信息展示区域
        status_frame = ttk.LabelFrame(main_frame, text="📊 状态信息", padding=10)
        status_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # 状态信息分类显示
        self.create_status_sections(status_frame)
    
    def create_status_sections(self, parent):
        """
        创建状态信息分类展示区域
        参数:
            parent: 父窗口
        """
        # 状态信息容器
        status_container = ttk.Frame(parent)
        status_container.pack(fill=tk.BOTH, expand=True)
        
        # 左侧状态信息
        left_frame = ttk.Frame(status_container)
        left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=5)
        
        # 右侧状态信息
        right_frame = ttk.Frame(status_container)
        right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=5)
        
        # 基本信息
        basic_frame = ttk.LabelFrame(left_frame, text="基本信息", padding=10)
        basic_frame.pack(fill=tk.X, padx=5, pady=5)
        
        self.basic_info = {
            "设备名称": ttk.Label(basic_frame, text="-"),
            "制造商": ttk.Label(basic_frame, text="-"),
            "产品型号": ttk.Label(basic_frame, text="-"),
            "序列号": ttk.Label(basic_frame, text="-"),
            "软件版本": ttk.Label(basic_frame, text="-"),
            "PJLink版本": ttk.Label(basic_frame, text="-")
        }
        
        # 基本信息布局 - 使用grid布局确保对齐
        basic_frame.columnconfigure(0, minsize=100)
        basic_frame.columnconfigure(1, weight=1)
        
        # 设备名称
        ttk.Label(basic_frame, text="设备名称:").grid(row=0, column=0, padx=5, pady=2, sticky=tk.W)
        self.basic_info["设备名称"].grid(row=0, column=1, padx=5, pady=2, sticky=tk.W)
        
        # 制造商
        ttk.Label(basic_frame, text="制造商:").grid(row=1, column=0, padx=5, pady=2, sticky=tk.W)
        self.basic_info["制造商"].grid(row=1, column=1, padx=5, pady=2, sticky=tk.W)
        
        # 产品型号
        ttk.Label(basic_frame, text="产品型号:").grid(row=2, column=0, padx=5, pady=2, sticky=tk.W)
        self.basic_info["产品型号"].grid(row=2, column=1, padx=5, pady=2, sticky=tk.W)
        
        # 序列号
        ttk.Label(basic_frame, text="序列号:").grid(row=3, column=0, padx=5, pady=2, sticky=tk.W)
        self.basic_info["序列号"].grid(row=3, column=1, padx=5, pady=2, sticky=tk.W)
        
        # 软件版本
        ttk.Label(basic_frame, text="软件版本:").grid(row=4, column=0, padx=5, pady=2, sticky=tk.W)
        self.basic_info["软件版本"].grid(row=4, column=1, padx=5, pady=2, sticky=tk.W)
        
        # PJLink版本
        ttk.Label(basic_frame, text="PJLink版本:").grid(row=5, column=0, padx=5, pady=2, sticky=tk.W)
        self.basic_info["PJLink版本"].grid(row=5, column=1, padx=5, pady=2, sticky=tk.W)
        
        # 电源状态
        power_frame = ttk.LabelFrame(left_frame, text="电源状态", padding=10)
        power_frame.pack(fill=tk.X, padx=5, pady=5)
        
        self.power_info = {
            "电源状态": ttk.Label(power_frame, text="-"),
            "上次状态变化": ttk.Label(power_frame, text="-")
        }
        
        # 电源状态布局 - 使用grid布局确保对齐
        power_frame.columnconfigure(0, minsize=100)
        power_frame.columnconfigure(1, weight=1)
        
        # 电源状态
        ttk.Label(power_frame, text="电源状态:").grid(row=0, column=0, padx=5, pady=2, sticky=tk.W)
        self.power_info["电源状态"].grid(row=0, column=1, padx=5, pady=2, sticky=tk.W)
        
        # 上次状态变化
        ttk.Label(power_frame, text="上次状态变化:").grid(row=1, column=0, padx=5, pady=2, sticky=tk.W)
        self.power_info["上次状态变化"].grid(row=1, column=1, padx=5, pady=2, sticky=tk.W)
        
        # 输入信号
        input_frame = ttk.LabelFrame(right_frame, text="输入信号", padding=10)
        input_frame.pack(fill=tk.X, padx=5, pady=5)
        
        self.input_info = {
            "当前输入": ttk.Label(input_frame, text="-"),
            "输入名称": ttk.Label(input_frame, text="-"),
            "分辨率": ttk.Label(input_frame, text="-"),
            "推荐分辨率": ttk.Label(input_frame, text="-")
        }
        
        # 输入信号布局 - 使用grid布局确保对齐
        input_frame.columnconfigure(0, minsize=100)
        input_frame.columnconfigure(1, weight=1)
        
        # 当前输入
        ttk.Label(input_frame, text="当前输入:").grid(row=0, column=0, padx=5, pady=2, sticky=tk.W)
        self.input_info["当前输入"].grid(row=0, column=1, padx=5, pady=2, sticky=tk.W)
        
        # 输入名称
        ttk.Label(input_frame, text="输入名称:").grid(row=1, column=0, padx=5, pady=2, sticky=tk.W)
        self.input_info["输入名称"].grid(row=1, column=1, padx=5, pady=2, sticky=tk.W)
        
        # 分辨率
        ttk.Label(input_frame, text="分辨率:").grid(row=2, column=0, padx=5, pady=2, sticky=tk.W)
        self.input_info["分辨率"].grid(row=2, column=1, padx=5, pady=2, sticky=tk.W)
        
        # 推荐分辨率
        ttk.Label(input_frame, text="推荐分辨率:").grid(row=3, column=0, padx=5, pady=2, sticky=tk.W)
        self.input_info["推荐分辨率"].grid(row=3, column=1, padx=5, pady=2, sticky=tk.W)
        
        # 光源信息
        lamp_frame = ttk.LabelFrame(right_frame, text="光源信息", padding=10)
        lamp_frame.pack(fill=tk.X, padx=5, pady=5)
        
        self.lamp_info = {
            "光源1使用时间": ttk.Label(lamp_frame, text="-"),
            "光源1状态": ttk.Label(lamp_frame, text="-"),
            "光源2使用时间": ttk.Label(lamp_frame, text="-"),
            "光源2状态": ttk.Label(lamp_frame, text="-")
        }
        
        # 光源信息布局 - 使用grid布局确保对齐
        lamp_frame.columnconfigure(0, minsize=120)
        lamp_frame.columnconfigure(1, weight=1)
        
        # 光源1使用时间
        ttk.Label(lamp_frame, text="光源1使用时间:").grid(row=0, column=0, padx=5, pady=2, sticky=tk.W)
        self.lamp_info["光源1使用时间"].grid(row=0, column=1, padx=5, pady=2, sticky=tk.W)
        
        # 光源1状态
        ttk.Label(lamp_frame, text="光源1状态:").grid(row=1, column=0, padx=5, pady=2, sticky=tk.W)
        self.lamp_info["光源1状态"].grid(row=1, column=1, padx=5, pady=2, sticky=tk.W)
        
        # 光源2使用时间
        ttk.Label(lamp_frame, text="光源2使用时间:").grid(row=2, column=0, padx=5, pady=2, sticky=tk.W)
        self.lamp_info["光源2使用时间"].grid(row=2, column=1, padx=5, pady=2, sticky=tk.W)
        
        # 光源2状态
        ttk.Label(lamp_frame, text="光源2状态:").grid(row=3, column=0, padx=5, pady=2, sticky=tk.W)
        self.lamp_info["光源2状态"].grid(row=3, column=1, padx=5, pady=2, sticky=tk.W)
        
        # 错误信息
        error_frame = ttk.LabelFrame(parent, text="⚠️ 错误信息", padding=10)
        error_frame.pack(fill=tk.X, padx=5, pady=5)
        
        self.error_info = {
            "风扇错误": ttk.Label(error_frame, text="-"),
            "光源错误": ttk.Label(error_frame, text="-"),
            "温度错误": ttk.Label(error_frame, text="-"),
            "盖板错误": ttk.Label(error_frame, text="-"),
            "过滤器错误": ttk.Label(error_frame, text="-"),
            "其他错误": ttk.Label(error_frame, text="-")
        }
        
        # 错误信息布局 - 使用grid布局确保对齐
        error_frame.columnconfigure(0, minsize=100)
        error_frame.columnconfigure(1, weight=1)
        error_frame.columnconfigure(2, minsize=100)
        error_frame.columnconfigure(3, weight=1)
        error_frame.columnconfigure(4, minsize=100)
        error_frame.columnconfigure(5, weight=1)
        
        # 第一行错误信息
        ttk.Label(error_frame, text="风扇错误:").grid(row=0, column=0, padx=5, pady=2, sticky=tk.W)
        self.error_info["风扇错误"].grid(row=0, column=1, padx=5, pady=2, sticky=tk.W)
        
        ttk.Label(error_frame, text="光源错误:").grid(row=0, column=2, padx=5, pady=2, sticky=tk.W)
        self.error_info["光源错误"].grid(row=0, column=3, padx=5, pady=2, sticky=tk.W)
        
        ttk.Label(error_frame, text="温度错误:").grid(row=0, column=4, padx=5, pady=2, sticky=tk.W)
        self.error_info["温度错误"].grid(row=0, column=5, padx=5, pady=2, sticky=tk.W)
        
        # 第二行错误信息
        ttk.Label(error_frame, text="盖板错误:").grid(row=1, column=0, padx=5, pady=2, sticky=tk.W)
        self.error_info["盖板错误"].grid(row=1, column=1, padx=5, pady=2, sticky=tk.W)
        
        ttk.Label(error_frame, text="过滤器错误:").grid(row=1, column=2, padx=5, pady=2, sticky=tk.W)
        self.error_info["过滤器错误"].grid(row=1, column=3, padx=5, pady=2, sticky=tk.W)
        
        ttk.Label(error_frame, text="其他错误:").grid(row=1, column=4, padx=5, pady=2, sticky=tk.W)
        self.error_info["其他错误"].grid(row=1, column=5, padx=5, pady=2, sticky=tk.W)
    
    def validate_ip(self, ip):
        """
        验证IP地址格式
        参数:
            ip: IP地址字符串
        返回:
            bool: 是否为有效IP地址
        """
        pattern = r"^((25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)\.){3}(25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)$"
        return re.match(pattern, ip) is not None
    
    def query_status(self):
        """
        查询设备状态
        """
        ip = self.ip_entry.get().strip()
        password = self.password_entry.get().strip()
        
        if not self.validate_ip(ip):
            messagebox.showerror("错误", "请输入有效的IP地址")
            return
        
        # 显示加载状态
        self.main_app.status_var.set(f"正在查询设备状态: {ip}...")
        self.query_button.config(state=tk.DISABLED)
        
        # 在新线程中执行查询
        def query_thread():
            try:
                # 执行状态查询
                status_data = self.main_app.loop.run_until_complete(self.get_device_status(ip, password))
                
                # 更新UI
                self.main_app.ui_queue.put(lambda: self.update_status_display(status_data))
                self.main_app.ui_queue.put(lambda: self.main_app.status_var.set(f"设备状态查询完成: {ip}"))
                self.main_app.ui_queue.put(lambda: self.query_button.config(state=tk.NORMAL))
                # 3秒后清空状态
                self.main_app.ui_queue.put(lambda: self.main_app.root.after(3000, lambda: self.main_app.status_var.set("就绪")))
            except Exception as e:
                error_msg = f"查询设备状态失败: {e}"
                self.main_app.ui_queue.put(lambda: messagebox.showerror("错误", error_msg))
                self.main_app.ui_queue.put(lambda: self.main_app.status_var.set(error_msg))
                self.main_app.ui_queue.put(lambda: self.query_button.config(state=tk.NORMAL))
                # 3秒后清空状态
                self.main_app.ui_queue.put(lambda: self.main_app.root.after(3000, lambda: self.main_app.status_var.set("就绪")))
        
        threading.Thread(target=query_thread, daemon=True).start()
    
    async def get_device_status(self, ip, password):
        """
        获取设备状态信息
        参数:
            ip: 设备IP地址
            password: 设备密码
        返回:
            dict: 设备状态信息
        """
        client = PJLinkClient()
        status_data = {
            "basic": {},
            "power": {},
            "input": {},
            "lamp": {},
            "error": {}
        }
        
        try:
            # 基本信息
            status_data["basic"]["name"] = await client.get_projector_name(ip, password)
            status_data["basic"]["manufacturer"] = await client.get_manufacturer_name(ip, password)
            status_data["basic"]["product"] = await client.get_product_name(ip, password)
            status_data["basic"]["serial"] = await client.get_serial_number(ip, password)
            status_data["basic"]["software"] = await client.get_software_version(ip, password)
            status_data["basic"]["pjlink_version"] = await client.get_class_information(ip, password)
            
            # 电源状态
            power_status = await client.get_power_status(ip, password)
            status_data["power"]["status"] = power_status
            
            # 输入信号
            input_status = await client.get_input_status(ip, password)
            status_data["input"]["status"] = input_status
            
            # 输入名称
            try:
                input_name = await client.get_input_terminal_name(ip, password, input_status)
                status_data["input"]["name"] = input_name
            except:
                status_data["input"]["name"] = "N/A"
            
            # 分辨率
            try:
                resolution = await client.get_input_resolution(ip, password)
                status_data["input"]["resolution"] = resolution
            except:
                status_data["input"]["resolution"] = "N/A"
            
            # 推荐分辨率
            try:
                recommended_res = await client.get_recommended_resolution(ip, password)
                status_data["input"]["recommended_res"] = recommended_res
            except:
                status_data["input"]["recommended_res"] = "N/A"
            
            # 光源信息
            lamp_info = await client.get_lamp_info(ip, password)
            status_data["lamp"]["info"] = lamp_info
            
            # 错误信息
            error_status = await client.get_error_status(ip, password)
            status_data["error"]["status"] = error_status
            
        finally:
            await client.close()
        
        return status_data
    
    def update_status_display(self, status_data):
        """
        更新状态显示
        参数:
            status_data: 设备状态信息
        """
        # 更新基本信息
        basic = status_data.get("basic", {})
        self.basic_info["设备名称"].config(text=basic.get("name", "-"))
        self.basic_info["制造商"].config(text=basic.get("manufacturer", "-"))
        self.basic_info["产品型号"].config(text=basic.get("product", "-"))
        self.basic_info["序列号"].config(text=basic.get("serial", "-"))
        self.basic_info["软件版本"].config(text=basic.get("software", "-"))
        self.basic_info["PJLink版本"].config(text=basic.get("pjlink_version", "-"))
        
        # 更新电源状态
        power = status_data.get("power", {})
        power_status = power.get("status", "-")
        self.power_info["电源状态"].config(text=power_status)
        
        # 更新输入信号
        input_data = status_data.get("input", {})
        self.input_info["当前输入"].config(text=input_data.get("status", "-"))
        self.input_info["输入名称"].config(text=input_data.get("name", "-"))
        self.input_info["分辨率"].config(text=input_data.get("resolution", "-"))
        self.input_info["推荐分辨率"].config(text=input_data.get("recommended_res", "-"))
        
        # 更新光源信息
        lamp = status_data.get("lamp", {})
        lamp_info = lamp.get("info", "-")
        if isinstance(lamp_info, list):
            if len(lamp_info) >= 2:
                self.lamp_info["光源1使用时间"].config(text=f"{lamp_info[0]}小时")
                self.lamp_info["光源1状态"].config(text="开启" if lamp_info[1] == "1" else "关闭")
            if len(lamp_info) >= 4:
                self.lamp_info["光源2使用时间"].config(text=f"{lamp_info[2]}小时")
                self.lamp_info["光源2状态"].config(text="开启" if lamp_info[3] == "1" else "关闭")
        else:
            self.lamp_info["光源1使用时间"].config(text="-")
            self.lamp_info["光源1状态"].config(text="-")
            self.lamp_info["光源2使用时间"].config(text="-")
            self.lamp_info["光源2状态"].config(text="-")
        
        # 更新错误信息
        error = status_data.get("error", {})
        error_status = error.get("status", "-")
        if isinstance(error_status, list) and len(error_status) >= 6:
            error_types = ["风扇错误", "光源错误", "温度错误", "盖板错误", "过滤器错误", "其他错误"]
            error_labels = list(self.error_info.values())
            
            for i, (error_type, label) in enumerate(zip(error_types, error_labels)):
                error_code = error_status[i]
                if error_code == "0":
                    label.config(text="正常", foreground="green")
                elif error_code == "1":
                    label.config(text="警告", foreground="orange")
                elif error_code == "2":
                    label.config(text="错误", foreground="red")
                else:
                    label.config(text="未知")
        else:
            for label in self.error_info.values():
                label.config(text="-")
    
    def clear_status(self):
        """
        清空状态显示
        """
        # 清空基本信息
        for label in self.basic_info.values():
            label.config(text="-")
        
        # 清空电源状态
        for label in self.power_info.values():
            label.config(text="-")
        
        # 清空输入信号
        for label in self.input_info.values():
            label.config(text="-")
        
        # 清空光源信息
        for label in self.lamp_info.values():
            label.config(text="-")
        
        # 清空错误信息
        for label in self.error_info.values():
            label.config(text="-", foreground="black")
        
        self.main_app.status_var.set("状态已清空")
        # 3秒后清空状态
        self.main_app.root.after(3000, lambda: self.main_app.status_var.set("就绪"))
