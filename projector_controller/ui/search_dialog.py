import asyncio
import threading
import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
from typing import List, Dict, Any

from ..utils.network_utils import NetworkUtils, PortScanner
from ..core.pjlink_protocol import PJLinkClient
from ..core.device_manager import Projector
from ..utils.font_manager import get_font_manager


class SearchDialog(tk.Frame):
    """设备搜索对话框"""
    def __init__(self, parent, controller):
        """
        初始化设备搜索对话框
        参数:
            parent: 父窗口
            controller: 控制器对象，用于访问设备管理器
        """
        super().__init__(parent)
        self.parent = parent
        self.controller = controller
        self.search_results = []
        self.is_searching = False
        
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
        
        # 搜索方式选择
        search_method_frame = ttk.LabelFrame(main_frame, text="搜索方式", padding=10)
        search_method_frame.pack(fill=tk.X, padx=5, pady=5)
        
        self.search_method_var = tk.StringVar(value="broadcast")
        
        # 广播搜索
        broadcast_frame = ttk.Frame(search_method_frame)
        broadcast_frame.pack(fill=tk.X, pady=2)
        ttk.Radiobutton(broadcast_frame, text="广播搜索", variable=self.search_method_var, value="broadcast").pack(side=tk.LEFT)
        ttk.Label(broadcast_frame, text="快速搜索同网段的投影机", foreground='red').pack(side=tk.LEFT, padx=10)
        
        # IP范围扫描
        ip_range_frame = ttk.Frame(search_method_frame)
        ip_range_frame.pack(fill=tk.X, pady=2)
        ttk.Radiobutton(ip_range_frame, text="IP范围扫描", variable=self.search_method_var, value="ip_range").pack(side=tk.LEFT)
        ttk.Label(ip_range_frame, text="扫描指定IP范围内的设备", foreground='red').pack(side=tk.LEFT, padx=10)
        
        # IP范围输入
        ip_input_frame = ttk.Frame(search_method_frame)
        ip_input_frame.pack(fill=tk.X, pady=5, padx=20)
        ttk.Label(ip_input_frame, text="起始IP:", width=10).pack(side=tk.LEFT)
        self.start_ip_var = tk.StringVar(value="192.168.1.1")
        ttk.Entry(ip_input_frame, textvariable=self.start_ip_var, width=15).pack(side=tk.LEFT, padx=5)
        ttk.Label(ip_input_frame, text="结束IP:", width=10).pack(side=tk.LEFT)
        self.end_ip_var = tk.StringVar(value="192.168.1.254")
        ttk.Entry(ip_input_frame, textvariable=self.end_ip_var, width=15).pack(side=tk.LEFT, padx=5)
        
        # CIDR网段扫描
        cidr_frame = ttk.Frame(search_method_frame)
        cidr_frame.pack(fill=tk.X, pady=2)
        ttk.Radiobutton(cidr_frame, text="CIDR网段扫描", variable=self.search_method_var, value="cidr").pack(side=tk.LEFT)
        ttk.Label(cidr_frame, text="使用CIDR格式扫描网段", foreground='red').pack(side=tk.LEFT, padx=10)
        
        # CIDR输入
        cidr_input_frame = ttk.Frame(search_method_frame)
        cidr_input_frame.pack(fill=tk.X, pady=5, padx=20)
        ttk.Label(cidr_input_frame, text="CIDR网段:", width=10).pack(side=tk.LEFT)
        self.cidr_var = tk.StringVar(value="192.168.1.0/24")
        ttk.Entry(cidr_input_frame, textvariable=self.cidr_var, width=20).pack(side=tk.LEFT, padx=5)
        
        # 搜索选项
        options_frame = ttk.LabelFrame(main_frame, text="搜索选项", padding=10)
        options_frame.pack(fill=tk.X, padx=5, pady=5)
        
        # 超时设置
        timeout_frame = ttk.Frame(options_frame)
        timeout_frame.pack(fill=tk.X, pady=2)
        ttk.Label(timeout_frame, text="超时时间:", width=10).pack(side=tk.LEFT)
        self.timeout_var = tk.IntVar(value=2)
        ttk.Spinbox(timeout_frame, from_=1, to=10, textvariable=self.timeout_var, width=5).pack(side=tk.LEFT, padx=5)
        ttk.Label(timeout_frame, text="秒", width=5).pack(side=tk.LEFT)
        
        # 线程数设置
        threads_frame = ttk.Frame(options_frame)
        threads_frame.pack(fill=tk.X, pady=2)
        ttk.Label(threads_frame, text="线程数:", width=10).pack(side=tk.LEFT)
        self.threads_var = tk.IntVar(value=20)
        ttk.Spinbox(threads_frame, from_=1, to=100, textvariable=self.threads_var, width=5).pack(side=tk.LEFT, padx=5)
        ttk.Label(threads_frame, text="线程", width=5).pack(side=tk.LEFT)
        
        # 搜索结果
        results_frame = ttk.LabelFrame(main_frame, text="搜索结果", padding=10)
        results_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # 搜索按钮框架（使用side=tk.BOTTOM确保显示在底部）
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(fill=tk.X, padx=5, pady=5, side=tk.BOTTOM)
        self.search_button = ttk.Button(button_frame, text="开始搜索", command=self.start_search)
        self.search_button.pack(side=tk.LEFT, padx=5)
        self.stop_button = ttk.Button(button_frame, text="停止搜索", command=self.stop_search, state=tk.DISABLED)
        self.stop_button.pack(side=tk.LEFT, padx=5)
        self.clear_button = ttk.Button(button_frame, text="清空结果", command=self.clear_results)
        self.clear_button.pack(side=tk.LEFT, padx=5)
        self.add_button = ttk.Button(button_frame, text="添加选中设备", command=self.add_selected_devices)
        self.add_button.pack(side=tk.RIGHT, padx=5)
        
        # 结果表格
        columns = ('ip', 'name', 'model', 'status')
        self.results_tree = ttk.Treeview(results_frame, columns=columns, show='headings')
        # 设置列标题
        self.results_tree.heading('ip', text='IP地址')
        self.results_tree.heading('name', text='设备名称')
        self.results_tree.heading('model', text='设备型号')
        self.results_tree.heading('status', text='状态')
        # 设置列宽
        self.results_tree.column('ip', width=120)
        self.results_tree.column('name', width=150)
        self.results_tree.column('model', width=150)
        self.results_tree.column('status', width=100)
        # 添加滚动条
        scrollbar = ttk.Scrollbar(results_frame, orient=tk.VERTICAL, command=self.results_tree.yview)
        self.results_tree.configure(yscroll=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.results_tree.pack(fill=tk.BOTH, expand=True)
        
        # 状态信息
        status_frame = ttk.Frame(main_frame)
        status_frame.pack(fill=tk.X, padx=5, pady=5)
        self.status_var = tk.StringVar(value="就绪")
        ttk.Label(status_frame, textvariable=self.status_var, anchor=tk.W).pack(fill=tk.X, expand=True)
    
    def start_search(self):
        """
        开始搜索设备
        """
        if self.is_searching:
            return
        
        # 清空之前的结果
        self.clear_results()
        
        # 设置搜索状态
        self.is_searching = True
        self.search_button.config(state=tk.DISABLED)
        self.stop_button.config(state=tk.NORMAL)
        self.status_var.set("正在搜索设备...")
        
        # 获取搜索参数
        search_method = self.search_method_var.get()
        timeout = self.timeout_var.get()
        threads = self.threads_var.get()
        
        # 验证输入
        if search_method == "ip_range":
            start_ip = self.start_ip_var.get().strip()
            end_ip = self.end_ip_var.get().strip()
            if not NetworkUtils.validate_ip(start_ip):
                messagebox.showerror("错误", "起始IP地址格式不正确")
                self.stop_search()
                return
            if not NetworkUtils.validate_ip(end_ip):
                messagebox.showerror("错误", "结束IP地址格式不正确")
                self.stop_search()
                return
        elif search_method == "cidr":
            cidr = self.cidr_var.get().strip()
            if not NetworkUtils.validate_cidr(cidr):
                messagebox.showerror("错误", "CIDR格式不正确")
                self.stop_search()
                return
        
        # 在新线程中执行搜索
        def search_thread():
            try:
                if search_method == "broadcast":
                    # 广播搜索
                    self.search_broadcast(timeout)
                elif search_method == "ip_range":
                    # IP范围扫描
                    start_ip = self.start_ip_var.get().strip()
                    end_ip = self.end_ip_var.get().strip()
                    self.search_ip_range(start_ip, end_ip, timeout, threads)
                elif search_method == "cidr":
                    # CIDR网段扫描
                    cidr = self.cidr_var.get().strip()
                    self.search_cidr(cidr, timeout, threads)
            finally:
                # 搜索完成
                self.is_searching = False
                self.search_button.config(state=tk.NORMAL)
                self.stop_button.config(state=tk.DISABLED)
                self.status_var.set(f"搜索完成，找到 {len(self.search_results)} 台设备")
        
        threading.Thread(target=search_thread, daemon=True).start()
    
    def stop_search(self):
        """
        停止搜索设备
        """
        self.is_searching = False
        self.search_button.config(state=tk.NORMAL)
        self.stop_button.config(state=tk.DISABLED)
        self.status_var.set("搜索已停止")
    
    def clear_results(self):
        """
        清空搜索结果
        """
        # 清空结果列表
        for item in self.results_tree.get_children():
            self.results_tree.delete(item)
        self.search_results = []
        self.status_var.set("就绪")
    
    def search_broadcast(self, timeout):
        """
        广播搜索设备
        参数:
            timeout: 超时时间（秒）
        """
        # 使用PortScanner进行广播搜索
        scanner = PortScanner(timeout=timeout)
        devices = scanner.broadcast_scan()
        
        # 处理搜索结果
        for device in devices:
            if not self.is_searching:
                break
            self.add_result(device)
    
    def search_ip_range(self, start_ip, end_ip, timeout, threads):
        """
        IP范围扫描
        参数:
            start_ip: 起始IP地址
            end_ip: 结束IP地址
            timeout: 超时时间（秒）
            threads: 线程数
        """
        # 使用PortScanner进行IP范围扫描
        scanner = PortScanner(timeout=timeout)
        devices = scanner.scan_ip_range(start_ip, end_ip, threads=threads)
        
        # 处理搜索结果
        for device in devices:
            if not self.is_searching:
                break
            self.add_result(device)
    
    def search_cidr(self, cidr, timeout, threads):
        """
        CIDR网段扫描
        参数:
            cidr: CIDR网段
            timeout: 超时时间（秒）
            threads: 线程数
        """
        # 使用PortScanner进行CIDR网段扫描
        scanner = PortScanner(timeout=timeout)
        devices = scanner.scan_cidr(cidr, threads=threads)
        
        # 处理搜索结果
        for device in devices:
            if not self.is_searching:
                break
            self.add_result(device)
    
    def add_result(self, device):
        """
        添加搜索结果
        参数:
            device: 设备信息字典
        """
        ip = device.get('ip')
        name = device.get('name', '未知')
        model = device.get('model', '未知')
        status = device.get('status', '在线')
        
        # 添加到结果列表
        self.search_results.append(device)
        
        # 添加到结果表格
        self.results_tree.insert('', tk.END, values=(ip, name, model, status))
        
        # 更新状态
        self.status_var.set(f"搜索中，已找到 {len(self.search_results)} 台设备")
    
    def add_selected_devices(self):
        """
        添加选中的设备到设备管理器
        """
        selected_items = self.results_tree.selection()
        if not selected_items:
            messagebox.showinfo("提示", "请先选择要添加的设备")
            return
        
        added_count = 0
        for item in selected_items:
            values = self.results_tree.item(item, "values")
            ip = values[0]
            name = values[1]
            
            # 检查设备是否已存在
            if self.controller.device_manager.get_projector(ip):
                continue
            
            # 创建新设备
            projector = Projector(name, ip, "")
            
            # 添加到设备管理器
            if self.controller.device_manager.add_projector(projector):
                added_count += 1
                # 立即获取状态
                async def update_status():
                    try:
                        await self.controller.device_manager.update_projector_status(projector)
                    except Exception:
                        pass
                
                # 在控制器的事件循环中执行
                if hasattr(self.controller, 'loop'):
                    self.controller.loop.run_until_complete(update_status())
        
        # 保存设备列表
        self.controller.save_projectors()
        
        # 刷新设备列表
        self.controller.fill_projector_tree()
        
        if added_count > 0:
            messagebox.showinfo("成功", f"已添加 {added_count} 台设备")
            self.status_var.set(f"已添加 {added_count} 台设备到设备列表")
        else:
            messagebox.showinfo("提示", "没有新设备可添加")
