import asyncio
import json
import os
import queue
import threading
import time
import traceback
from datetime import datetime
from tkinter import ttk, messagebox, scrolledtext
import tkinter as tk
from typing import Dict, List, Optional, Any, Callable

import pytz

from ..core.device_manager import Projector, DeviceManager
from ..core.task_scheduler import Scheduler, ScheduledTask, TaskActionManager
from ..core.pjlink_protocol import PJLinkClient, SignalSourceManager, MUTE_TYPE_MAP
from ..core.status_monitor import StatusMonitor
from ..utils.logger import logger, LOG_MAX_LINES, save_log_config as save_log_config_func
from ..utils.error_handler import ErrorHandler
from ..utils.config_manager import get_config_dir
from ..utils.system_tray import SystemTray
from ..utils.font_manager import get_font_manager
from ..utils.resource_utils import resource_path
from .device_dialogs import AddProjectorDialog, EditProjectorDialog
from .task_dialogs import AddTaskDialog, EditTaskDialog
from .search_dialog import SearchDialog
from .settings_dialog import SettingsDialog
from .status_query_tab import StatusQueryTab

# 获取配置目录
CONFIG_DIR = get_config_dir()
PROJECTOR_FILE = str(CONFIG_DIR / "projectors.json")
TIMEZONE = pytz.timezone("Asia/Shanghai")


class ProjectorController:
    """投影机集中控制系统主窗口类"""
    def __init__(self, root):
        """
        初始化主窗口
        参数:
            root: Tk根窗口
        """
        try:
            logger.info("开始初始化主窗口...")
            self.root = root
            self.root.title("投影机集中控制系统 V3.8")
            # 设置窗口图标
            logger.info("正在设置窗口图标...")
            icon_path = resource_path("icon.ico")
            if os.path.exists(icon_path):
                try:
                    self.root.iconbitmap(icon_path)
                    logger.info("窗口图标设置成功")
                except Exception as e:
                    logger.warning(f"设置窗口图标失败: {e}")
            else:
                logger.warning(f"图标文件不存在: {icon_path}")
            # 自动检测并适配屏幕分辨率
            logger.info("正在适配屏幕分辨率...")
            self.adapt_to_screen()
            logger.info(f"窗口大小: {self.root.winfo_width()}x{self.root.winfo_height()}")
            
            # 配置字体样式
            logger.info("正在配置字体样式...")
            self.configure_fonts()
            
            # 初始化设备管理器
            logger.info("正在初始化设备管理器...")
            self.device_manager = DeviceManager()
            self.load_projectors()
            logger.info(f"加载设备数量: {len(self.device_manager.get_all_projectors())}")
            
            # UI队列，用于线程安全的UI更新
            logger.info("正在初始化UI队列...")
            self.ui_queue = queue.Queue()
            self.poll_ui_queue()
            
            # 创建并保存事件循环
            logger.info("正在创建事件循环...")
            self.loop = asyncio.new_event_loop()
            # 创建全局信号量实例，限制并发连接数
            self.semaphore = asyncio.Semaphore(20)
            logger.info("事件循环创建成功")
            
            # 初始化调度器
            logger.info("正在初始化调度器...")
            self.scheduler = Scheduler(self.device_manager.get_all_projectors(), self.log)
            self.scheduler.start()
            logger.info("调度器启动成功")
            
            # 初始化状态监控器
            logger.info("正在初始化状态监控器...")
            self.status_monitor = StatusMonitor()
            logger.info("状态监控器初始化成功")
            
            # 添加窗口关闭事件处理
            logger.info("正在添加窗口事件处理...")
            self.root.protocol("WM_DELETE_WINDOW", self.on_close)
            # 添加窗口最小化事件处理
            self.root.protocol("WM_ICONIFY_WINDOW", self.on_minimize)
            # 添加窗口隐藏事件处理（捕获所有隐藏操作，包括最小化）
            self.root.bind("<Unmap>", self.on_unmap)
            
            # 初始化状态通知服务
            self.notifier_running = False
            self.notifier_thread = None
            
            # 构建UI
            logger.info("正在构建UI界面...")
            self.build_ui()
            logger.info("UI界面构建成功")
            
            # 启动状态通知服务
            logger.info("正在启动状态通知服务...")
            self.start_status_notifier()
            
            # 启动连接池定期清理任务
            logger.info("正在启动连接池清理任务...")
            self.start_pool_cleanup_task()
            
            # 启动PJLinkClient的连接池清理线程
            logger.info("正在启动PJLinkClient连接池清理线程...")
            PJLinkClient.start_pool_cleanup()
            
            logger.info("主窗口初始化完成")
            # 添加一个简单的测试，确保窗口可见
            logger.info(f"窗口状态: 可见={self.root.winfo_ismapped()}, 存在={self.root.winfo_exists()}")
            # 强制窗口显示
            self.root.update()
            self.root.deiconify()
            logger.info(f"窗口状态(更新后): 可见={self.root.winfo_ismapped()}, 存在={self.root.winfo_exists()}")
            logger.info("主窗口初始化完成，等待主循环运行")
        except Exception as e:
            error_msg = f"主窗口初始化失败: {e}"
            logger.error(error_msg)
            logger.error(traceback.format_exc())
            messagebox.showerror("错误", error_msg)
            # 确保程序不会立即退出
            if hasattr(self, 'root'):
                logger.info("在异常处理中启动主循环")
                self.root.mainloop()

    def adapt_to_screen(self):
        """
        适配屏幕分辨率并居中显示窗口
        """
        # 获取屏幕宽度和高度
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        # 窗口尺寸配置
        WINDOW_WIDTH_RATIO = 0.8 * (2/3)  # 窗口宽度占屏幕宽度的比例
        WINDOW_HEIGHT_RATIO = 0.8  # 窗口高度占屏幕高度的比例
        SIZE_INCREMENT = 50  # 尺寸增加量（像素）
        MIN_WINDOW_WIDTH = 600  # 最小窗口宽度
        MIN_WINDOW_HEIGHT = 500  # 最小窗口高度
        # 直接计算窗口尺寸
        window_width = int(screen_width * WINDOW_WIDTH_RATIO) + SIZE_INCREMENT
        window_height = int(screen_height * WINDOW_HEIGHT_RATIO) + SIZE_INCREMENT
        # 应用最小窗口尺寸限制
        window_width = max(window_width, MIN_WINDOW_WIDTH)
        window_height = max(window_height, MIN_WINDOW_HEIGHT)
        # 计算窗口在屏幕中央的位置
        x = (screen_width - window_width) // 2
        y = (screen_height - window_height) // 2
        # 设置窗口大小和位置
        self.root.geometry(f"{window_width}x{window_height}+{x}+{y}")
        # 强制窗口更新，确保尺寸立即生效
        self.root.update()
    
    def configure_fonts(self):
        """
        配置字体样式
        """
        # 获取字体管理器实例
        font_manager = get_font_manager()
        # 配置所有ttk样式的字体
        font_manager.configure_all_styles()
        # 根据DPI更新字体设置
        font_manager.update_for_dpi(self.root)

    def on_close(self):
        """
        窗口关闭时的清理操作
        """
        # 显示确认对话框
        result = messagebox.askyesno("确认", "确定要关闭程序吗？")
        if result:
            # 用户选择是，关闭程序
            self.log("开始关闭程序...")
            # 停止调度器
            if hasattr(self, 'scheduler'):
                self.scheduler.running = False
                self.log("已停止调度器")
            # 停止状态通知服务
            if hasattr(self, 'notifier_running') and self.notifier_running:
                self.notifier_running = False
                if hasattr(self, 'notifier_thread') and self.notifier_thread:
                    self.notifier_thread.join(timeout=2)
                self.log("已停止状态通知服务")
            # 停止连接池清理任务
            if hasattr(self, 'pool_cleanup_running') and self.pool_cleanup_running:
                self.pool_cleanup_running = False
                if hasattr(self, 'pool_cleanup_thread') and self.pool_cleanup_thread:
                    self.pool_cleanup_thread.join(timeout=2)
                self.log("已停止连接池清理任务")
            # 关闭事件循环
            if hasattr(self, 'loop') and not self.loop.is_closed():
                try:
                    # 取消所有待处理的任务
                    tasks = asyncio.all_tasks(self.loop)
                    if tasks:
                        for task in tasks:
                            task.cancel()
                        # 等待任务取消完成
                        self.loop.run_until_complete(asyncio.gather(*tasks, return_exceptions=True))
                    # 关闭事件循环
                    self.loop.close()
                    self.log("已关闭事件循环")
                except Exception as e:
                    error_msg = f"关闭事件循环时出错: {e} (类型: {type(e).__name__})"
                    self.log(error_msg)
                    logger.error(f"详细错误: {error_msg}")
            # 保存数据
            self.save_projectors()
            # 关闭窗口
            self.log("程序已关闭")
            self.root.destroy()
        else:
            # 用户选择否，保持窗口不变
            return

    def on_minimize(self):
        """
        窗口最小化时的处理操作
        """
        # 最小化到系统托盘
        self.minimize_to_tray()
        
    def on_unmap(self, event):
        """
        窗口被隐藏时的处理操作
        参数:
            event: 事件对象
        """
        # 检查是否是最小化操作
        if self.root.state() == 'iconic':
            # 取消默认的最小化行为
            self.root.deiconify()
            # 最小化到系统托盘
            self.minimize_to_tray()

    def __del__(self):
        """
        清理资源（作为后备机制）
        """
        if hasattr(self, 'loop') and not self.loop.is_closed():
            try:
                self.loop.close()
            except Exception:
                pass

    def load_projectors(self):
        """
        加载设备列表
        """
        # 检查旧位置是否存在配置文件
        old_projector_file = "projectors.json"
        # 检查是否有迁移标记文件
        migration_flag_file = str(CONFIG_DIR / ".migration_completed")
        if os.path.exists(old_projector_file) and not os.path.exists(PROJECTOR_FILE) and not os.path.exists(migration_flag_file):
            # 询问用户是否迁移配置
            # 创建自定义对话框，包含"不再提醒"选项
            # 先显示迁移提示
            result = messagebox.askyesnocancel(
                "配置迁移", 
                f"发现旧位置的配置文件\n{old_projector_file}\n是否迁移到新位置？\n{PROJECTOR_FILE}\n\n取消将不再提示"
            )
            if result is None:
                # 用户选择取消，不创建迁移标记文件
                # 下次启动时会再次提示迁移
                self.log("用户选择取消配置迁移")
            elif result:
                # 用户选择迁移
                try:
                    # 读取旧配置
                    with open(old_projector_file, "r", encoding="utf-8") as f:
                        old_config = json.load(f)
                    # 写入新位置
                    with open(PROJECTOR_FILE, "w", encoding="utf-8") as f:
                        json.dump(old_config, f, ensure_ascii=False, indent=2)
                    # 创建迁移标记文件
                    with open(migration_flag_file, "w", encoding="utf-8") as f:
                        f.write("migrated=true\n")
                    self.log(f"已迁移配置文件从 {old_projector_file} 到 {PROJECTOR_FILE}")
                    # 加载迁移后的配置
                    self.device_manager.from_dict_list(old_config)
                    return
                except Exception as e:
                    self.log(f"迁移配置文件失败: {e}")
        # 正常加载配置
        if os.path.exists(PROJECTOR_FILE):
            with open(PROJECTOR_FILE, "r", encoding="utf-8") as f:
                self.device_manager.from_dict_list(json.load(f))

    def save_projectors(self):
        """
        保存设备列表
        """
        with open(PROJECTOR_FILE, "w", encoding="utf-8") as f:
            json.dump(self.device_manager.to_dict_list(), f, ensure_ascii=False, indent=2)

    def poll_ui_queue(self):
        """
        轮询UI队列，处理线程安全的UI更新
        """
        try:
            while True:
                func = self.ui_queue.get_nowait()
                func()
        except queue.Empty:
            pass
        self.root.after(100, self.poll_ui_queue)

    def build_ui(self):
        """
        构建UI界面
        """
        # 创建菜单栏
        self.create_menu_bar()
        
        # 创建右上角控制按钮区域
        self.create_control_buttons()
        
        # 创建状态栏
        self.create_status_bar()
        nb = ttk.Notebook(self.root)
        nb.pack(fill=tk.BOTH, expand=True, padx=10, pady=(5, 10))
        self.build_projector_tab(nb)
        self.build_search_tab(nb)
        self.build_status_query_tab(nb)
        self.build_schedule_tab(nb)
        self.build_settings_tab(nb)
        self.build_help_tab(nb)

    def build_status_query_tab(self, nb):
        """
        构建状态查询选项卡
        参数:
            nb: 标签页控件
        """
        frm = ttk.Frame(nb)
        nb.add(frm, text="状态查询")
        StatusQueryTab(frm, self)

    def create_menu_bar(self):
        """
        创建菜单栏
        """
        # 移除顶部菜单栏，所有功能将整合到标签页中
        pass

    def create_control_buttons(self):
        """
        创建右上角控制按钮区域
        """
        # 创建控制按钮框架
        control_frame = ttk.Frame(self.root)
        control_frame.pack(side=tk.TOP, anchor=tk.NE, padx=10, pady=5)
        # 移除测试托盘按钮，最小化功能已集成到标准最小化按钮中

    def minimize_to_tray(self):
        """
        最小化到托盘
        """
        try:
            logger.info("最小化到托盘")
            # 隐藏主窗口
            self.root.withdraw()
            # 创建系统托盘
            self.create_system_tray()
            # 显示提示信息
            self.log("程序已最小化到托盘")
        except Exception as e:
            error_msg = f"最小化到托盘失败: {e}"
            logger.error(error_msg)
            self.log(error_msg)

    def create_status_bar(self):
        """
        创建状态栏
        """
        # 创建状态栏框架
        status_frame = ttk.Frame(self.root, relief=tk.SUNKEN)
        status_frame.pack(side=tk.BOTTOM, fill=tk.X)
        # 状态消息
        self.status_var = tk.StringVar(value="就绪")
        status_label = ttk.Label(status_frame, textvariable=self.status_var, anchor=tk.W)
        status_label.pack(side=tk.LEFT, padx=10, pady=2, fill=tk.X, expand=True)
        # 进度条
        self.progress_var = tk.DoubleVar(value=0)
        self.progress_bar = ttk.Progressbar(status_frame, variable=self.progress_var, length=200, mode='determinate')
        self.progress_bar.pack(side=tk.LEFT, padx=10, pady=2)
        self.progress_bar.pack_forget()  # 初始隐藏
        # 系统时间显示
        def update_time():
            current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            time_var.set(current_time)
            self.root.after(1000, update_time)
        time_var = tk.StringVar()
        time_label = ttk.Label(status_frame, textvariable=time_var)
        time_label.pack(side=tk.RIGHT, padx=10, pady=2)
        update_time()

    def show_progress(self, max_value=100, message="正在处理..."):
        """
        显示进度条
        参数:
            max_value (int): 进度条最大值
            message (str): 进度条显示的消息
        """
        self.progress_var.set(0)
        self.progress_bar.config(maximum=max_value)
        self.progress_bar.pack(side=tk.LEFT, padx=10, pady=2)
        self.status_var.set(message)
        self.root.update_idletasks()

    def update_progress(self, value, message=None):
        """
        更新进度条
        参数:
            value (int): 进度值
            message (str): 可选的进度消息
        """
        self.progress_var.set(value)
        if message:
            self.status_var.set(message)
        self.root.update_idletasks()

    def hide_progress(self, final_message=None):
        """
        隐藏进度条
        参数:
            final_message (str): 操作完成后的最终消息
        """
        self.progress_bar.pack_forget()
        if final_message:
            self.status_var.set(final_message)
            # 3秒后恢复就绪状态
            self.root.after(3000, lambda: self.status_var.set("就绪"))
        else:
            self.status_var.set("就绪")
        self.root.update_idletasks()

    def show_success_message(self, message):
        """
        显示成功消息
        参数:
            message (str): 成功消息内容
        """
        self.status_var.set(f"✅ {message}")
        self.root.update_idletasks()
        # 3秒后恢复就绪状态
        self.root.after(3000, lambda: self.status_var.set("就绪"))

    def show_error_message(self, message):
        """
        显示错误消息
        参数:
            message (str): 错误消息内容
        """
        self.status_var.set(f"❌ {message}")
        self.root.update_idletasks()
        # 3秒后恢复就绪状态
        self.root.after(3000, lambda: self.status_var.set("就绪"))

    def show_info_message(self, message):
        """
        显示信息消息
        参数:
            message (str): 信息消息内容
        """
        self.status_var.set(f"ℹ️ {message}")
        self.root.update_idletasks()
        # 3秒后恢复就绪状态
        self.root.after(3000, lambda: self.status_var.set("就绪"))

    def build_projector_tab(self, nb):
        """
        构建投影机管理选项卡
        参数:
            nb: 标签页控件
        """
        frm = ttk.Frame(nb)
        nb.add(frm, text="投影管理")
        # 主框架
        main_frame = ttk.Frame(frm, padding=10)
        main_frame.pack(fill=tk.BOTH, expand=True)
        # 设备列表
        list_frame = ttk.LabelFrame(main_frame, text="📋 设备列表", padding=10)
        list_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        # 创建树形视图
        columns = ('select', 'name', 'ip', 'status', 'signal_source', 'lamp_hours', 'tasks', 'alert')
        self.projector_tree = ttk.Treeview(list_frame, columns=columns, show='headings')
        # 设置选择模式为多选
        self.projector_tree.configure(selectmode='extended')
        # 设置列标题
        self.projector_tree.heading('select', text='选择')
        self.projector_tree.heading('name', text='设备名称')
        self.projector_tree.heading('ip', text='IP地址')
        self.projector_tree.heading('status', text='状态')
        self.projector_tree.heading('signal_source', text='信号源')
        self.projector_tree.heading('lamp_hours', text='光源时长')
        self.projector_tree.heading('tasks', text='任务名称')
        self.projector_tree.heading('alert', text='⚠️ 状态预警')
        # 设置列宽
        self.projector_tree.column('select', width=60)
        self.projector_tree.column('name', width=150)
        self.projector_tree.column('ip', width=120)
        self.projector_tree.column('status', width=80)
        self.projector_tree.column('signal_source', width=100)
        self.projector_tree.column('lamp_hours', width=80)
        self.projector_tree.column('tasks', width=200)
        self.projector_tree.column('alert', width=180)
        # 绑定点击事件，实现复选框功能
        self.projector_tree.bind('<ButtonRelease-1>', self.on_treeview_click)
        # 配置样式
        self.projector_tree.tag_configure('critical', background='#ffebee')
        self.projector_tree.tag_configure('warning', background='#fff3e0')
        # 添加滚动条
        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.projector_tree.yview)
        self.projector_tree.configure(yscroll=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.projector_tree.pack(fill=tk.BOTH, expand=True)
        # 设备操作按钮
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(fill=tk.X, padx=5, pady=5)
        # 左侧按钮容器
        left_buttons = ttk.Frame(button_frame)
        left_buttons.pack(side=tk.LEFT, fill=tk.X, expand=True)
        # 添加设备按钮
        ttk.Button(left_buttons, text="添加设备", command=self.add_projector).pack(side=tk.LEFT, padx=5)
        # 编辑设备按钮
        ttk.Button(left_buttons, text="编辑设备", command=self.edit_projector).pack(side=tk.LEFT, padx=5)
        # 删除设备按钮
        ttk.Button(left_buttons, text="删除设备", command=self.delete_projector).pack(side=tk.LEFT, padx=5)
        # 刷新状态按钮
        ttk.Button(left_buttons, text="刷新状态", command=self.refresh_status).pack(side=tk.LEFT, padx=5)
        # 开机按钮
        ttk.Button(left_buttons, text="开机", command=lambda: self.control("on")).pack(side=tk.LEFT, padx=5)
        # 关机按钮
        ttk.Button(left_buttons, text="关机", command=lambda: self.control("off")).pack(side=tk.LEFT, padx=5)
        # 计划任务绑定按钮
        ttk.Button(left_buttons, text="绑定计划任务", command=self.bind_task_to_projector).pack(side=tk.LEFT, padx=5)
        # 右侧按钮容器
        right_buttons = ttk.Frame(button_frame)
        right_buttons.pack(side=tk.RIGHT, fill=tk.X)
        # 全选按钮
        self.select_all_var = tk.BooleanVar()
        ttk.Checkbutton(right_buttons, text="全选", variable=self.select_all_var, command=self.toggle_select_all).pack(side=tk.RIGHT, padx=5)
        # 设备计数
        self.device_count_var = tk.StringVar(value="设备数量: 0")
        ttk.Label(right_buttons, textvariable=self.device_count_var).pack(side=tk.RIGHT, padx=5)
        # 信号源快捷切换面板
        source_frame = ttk.LabelFrame(main_frame, text="信号源快捷切换", padding=10)
        source_frame.pack(fill=tk.X, padx=5, pady=5)
        # 信号源按钮容器
        source_buttons = ttk.Frame(source_frame)
        source_buttons.pack(fill=tk.X, expand=True)
        # 使用SignalSourceManager的信号源映射和颜色映射
        source_map = SignalSourceManager.SIGNAL_SOURCE_MAP
        # 添加信号源按钮
        for source, code in source_map.items():
            def create_source_button(source, code):
                def switch_source():
                    items = self.projector_tree.selection()
                    if not items:
                        messagebox.showinfo("提示", "请先选择投影机")
                        return
                    # 显示操作反馈
                    self.status_var.set(f"正在切换信号源至{source}...")
                    # 执行信号源切换
                    def switch_thread():
                        selected_projectors = []
                        for item in items:
                            values = self.projector_tree.item(item, "values")
                            ip = values[1]
                            # 查找对应的设备对象
                            projector = self.device_manager.get_projector(ip)
                            if projector:
                                selected_projectors.append(projector)
                        if not selected_projectors:
                            self.status_var.set("未找到选中的投影机")
                            self.root.after(3000, lambda: self.status_var.set("就绪"))
                            return
                        # 使用TaskActionManager的批量执行方法
                        async def execute_switch():
                            results = await TaskActionManager.execute_actions_batch(
                                "切换信号源", 
                                selected_projectors, 
                                signal_source=source
                            )
                            return results
                        # 使用全局事件循环执行
                        try:
                            results = self.loop.run_until_complete(execute_switch())
                            # 分析执行结果
                            success_count = 0
                            failure_count = 0
                            error_messages = []
                            for result in results:
                                if result["status"] == "成功":
                                    success_count += 1
                                    self.log(f"已切换信号源至{source}: {result['name']}")
                                else:
                                    failure_count += 1
                                    error_msg = f"切换信号源失败: {result['name']} - {result['error']}"
                                    error_messages.append(error_msg)
                                    self.log(error_msg)
                            # 切换完成后刷新状态
                            self.refresh_status()
                            # 显示执行结果
                            if failure_count == 0:
                                self.status_var.set(f"信号源已成功切换至{source}")
                            elif success_count == 0:
                                self.status_var.set(f"所有投影机切换信号源失败")
                                # 显示详细错误信息
                                if error_messages:
                                    error_details = "\n".join(error_messages[:3])  # 只显示前3个错误
                                    if len(error_messages) > 3:
                                        error_details += f"\n...等{len(error_messages) - 3}个错误"
                                    messagebox.showerror("切换失败", f"所有投影机切换信号源失败:\n\n{error_details}")
                            else:
                                self.status_var.set(f"信号源切换部分成功 ({success_count}/{len(results)})")
                                # 显示部分失败信息
                                if error_messages:
                                    error_details = "\n".join(error_messages[:3])
                                    if len(error_messages) > 3:
                                        error_details += f"\n...等{len(error_messages) - 3}个错误"
                                    messagebox.showwarning("部分失败", f"部分投影机切换信号源失败:\n\n{error_details}")
                            # 3秒后清空状态
                            self.root.after(3000, lambda: self.status_var.set("就绪"))
                        except Exception as e:
                            # 显示失败反馈
                            error_msg = f"切换信号源失败: {e}"
                            self.status_var.set(error_msg)
                            self.log(error_msg)
                            # 3秒后清空状态
                            self.root.after(3000, lambda: self.status_var.set("就绪"))
                    # 在新线程中执行
                    threading.Thread(target=switch_thread, daemon=True).start()
                # 创建按钮
                button = ttk.Button(source_buttons, text=source, command=switch_source)
                button.pack(side=tk.LEFT, padx=5, pady=5)
            create_source_button(source, code)
        # 填充设备列表
        self.fill_projector_tree()
        # 绑定双击事件
        self.projector_tree.bind('<Double-1>', lambda e: self.edit_projector())
        # 绑定右键菜单事件
        self.projector_tree.bind('<Button-3>', self.show_projector_context_menu)

    def build_search_tab(self, nb):
        """
        构建投影机搜索选项卡
        参数:
            nb: 标签页控件
        """
        frm = ttk.Frame(nb)
        nb.add(frm, text="投影搜索")
        # 使用SearchDialog类
        search_dialog = SearchDialog(frm, self)
        search_dialog.pack(fill=tk.BOTH, expand=True)

    def build_schedule_tab(self, nb):
        """
        构建定时任务选项卡
        参数:
            nb: 标签页控件
        """
        frm = ttk.Frame(nb)
        nb.add(frm, text="定时任务")
        # 主框架
        main_frame = ttk.Frame(frm, padding=10)
        main_frame.pack(fill=tk.BOTH, expand=True)
        # 任务列表
        list_frame = ttk.LabelFrame(main_frame, text="⏰ 定时任务", padding=10)
        list_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        # 创建树形视图
        columns = ('name', 'action', 'signal_source', 'mute_type', 'volume', 'time', 'days', 'enabled', 'last_executed', 'next_execution')
        self.task_tree = ttk.Treeview(list_frame, columns=columns, show='headings')
        # 设置列标题
        self.task_tree.heading('name', text='任务名称')
        self.task_tree.heading('action', text='操作')
        self.task_tree.heading('signal_source', text='信号源')
        self.task_tree.heading('mute_type', text='静音类型')
        self.task_tree.heading('volume', text='音量')
        self.task_tree.heading('time', text='执行时间')
        self.task_tree.heading('days', text='执行天数')
        self.task_tree.heading('enabled', text='启用')
        self.task_tree.heading('last_executed', text='上次执行')
        self.task_tree.heading('next_execution', text='下次执行')
        # 设置列宽
        self.task_tree.column('name', width=120)
        self.task_tree.column('action', width=100)
        self.task_tree.column('signal_source', width=80)
        self.task_tree.column('mute_type', width=100)
        self.task_tree.column('volume', width=60)
        self.task_tree.column('time', width=100)
        self.task_tree.column('days', width=120)
        self.task_tree.column('enabled', width=60)
        self.task_tree.column('last_executed', width=120)
        self.task_tree.column('next_execution', width=120)
        # 添加滚动条
        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.task_tree.yview)
        self.task_tree.configure(yscroll=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.task_tree.pack(fill=tk.BOTH, expand=True)
        # 任务操作按钮
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(fill=tk.X, padx=5, pady=5)
        # 添加任务按钮
        ttk.Button(button_frame, text="添加任务", command=self.add_task).pack(side=tk.LEFT, padx=5)
        # 编辑任务按钮
        ttk.Button(button_frame, text="编辑任务", command=self.edit_task).pack(side=tk.LEFT, padx=5)
        # 删除任务按钮
        ttk.Button(button_frame, text="删除任务", command=self.delete_task).pack(side=tk.LEFT, padx=5)
        # 立即执行按钮
        ttk.Button(button_frame, text="立即执行", command=self.execute_task_now).pack(side=tk.LEFT, padx=5)
        # 刷新任务列表
        self.fill_task_tree()
        # 绑定双击事件
        self.task_tree.bind('<Double-1>', lambda e: self.edit_task())

    def build_settings_tab(self, nb):
        """
        构建设置选项卡
        参数:
            nb: 标签页控件
        """
        frm = ttk.Frame(nb)
        nb.add(frm, text="系统设置")
        # 使用SettingsDialog类
        settings_dialog = SettingsDialog(frm, self)
        settings_dialog.pack(fill=tk.BOTH, expand=True)

    def build_help_tab(self, nb):
        """
        构建帮助标签页
        参数:
            nb: 标签页控件
        """
        frm = ttk.Frame(nb)
        nb.add(frm, text="说明文档")
        # 主框架
        main_frame = ttk.Frame(frm, padding=10)
        main_frame.pack(fill=tk.BOTH, expand=True)
        # 使用说明
        help_frame = ttk.LabelFrame(main_frame, text="📖 使用说明", padding=10)
        help_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        help_text = """
投影机集中控制系统 V3.8 使用说明
1. 设备管理
   - 添加设备：点击"添加设备"按钮，填写设备信息
   - 编辑设备：选择设备后点击"编辑设备"按钮
   - 删除设备：选择设备后点击"删除设备"按钮
   - 刷新状态：点击"刷新状态"按钮更新设备状态
2. 投影机搜索
   - 广播搜索：快速搜索同网段的投影机
   - IP范围扫描：扫描指定IP范围内的设备
   - CIDR网段扫描：使用CIDR格式扫描网段
   - 搜索结果可直接添加到设备列表
3. 定时任务
   - 添加任务：设置任务名称、操作、时间和执行天数
   - 编辑任务：修改现有任务的设置
   - 删除任务：删除不需要的任务
   - 立即执行：手动触发任务执行
4. 系统设置
   - 日志设置：设置日志最大行数
   - 网络设置：设置连接超时时间
   - 数据管理：导入/导出设备列表
   - 通知设置：设置状态检查间隔
5. 快捷键
   - 双击设备：编辑设备信息
   - 双击任务：编辑任务设置
6. 注意事项
   - 确保网络连接正常
   - 设备需要支持PJLink协议
   - 批量操作可能会占用较多网络带宽
   - 定时任务依赖于程序运行状态
7. 故障排查
   - 无法连接设备：检查网络连接和IP地址
   - 状态更新失败：检查设备是否在线
   - 搜索无结果：检查网络范围和设备是否支持PJLink
   - 定时任务不执行：检查任务启用状态和系统时间
如有问题，请查看日志文件或联系技术支持。
        """
        # 创建文本框
        text = scrolledtext.ScrolledText(help_frame, wrap=tk.WORD, width=80, height=30)
        text.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        text.insert(tk.END, help_text)
        text.config(state=tk.DISABLED)
        # 关于信息
        about_frame = ttk.LabelFrame(main_frame, text="ℹ️ 关于", padding=10)
        about_frame.pack(fill=tk.X, padx=5, pady=5)
        about_text = """
投影机集中控制系统 V3.8
版本：3.8
作者：HisokaH & 5512162@qq.com
日期：2026-02-03
功能特点：
- 支持PJLink协议的投影机集中管理
- 多种搜索方式（广播、IP范围、CIDR）
- 定时任务（开机、关机）
- 实时状态监控
- 光源时长统计
- 批量操作支持
- 配置文件自动迁移
- 连接池管理
- 窗口尺寸优化，消除启动时尺寸跳动
系统要求：
- Windows
使用说明：
1. 添加投影机设备
2. 配置IP地址和密码
3. 创建定时任务
4. 监控设备状态
版权所有 © 2026 HisokaH & 5512162@qq.com
保留所有权利。
        """
        # 创建文本框
        about_text_widget = scrolledtext.ScrolledText(about_frame, wrap=tk.WORD, width=80, height=15)
        about_text_widget.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        about_text_widget.insert(tk.END, about_text)
        about_text_widget.config(state=tk.DISABLED)

    def show_projector_context_menu(self, event):
        """
        显示设备右键上下文菜单
        参数:
            event: 事件对象
        """
        # 检查是否有选中的项目
        item = self.projector_tree.identify_row(event.y)
        if not item:
            return
        # 选中点击的项目
        self.projector_tree.selection_set(item)
        # 创建上下文菜单
        context_menu = tk.Menu(self.root, tearoff=0)
        # 添加菜单项
        context_menu.add_command(label="刷新设备状态", command=lambda: self.refresh_selected_device(item))
        context_menu.add_separator()
        context_menu.add_command(label="远程开机", command=lambda: self.remote_control_device(item, "on"))
        context_menu.add_command(label="远程关机", command=lambda: self.remote_control_device(item, "off"))
        context_menu.add_separator()
        context_menu.add_command(label="绑定计划任务", command=self.bind_task_to_projector)
        context_menu.add_command(label="查看绑定的计划任务", command=self.view_projector_tasks)
        # 计算菜单显示位置，确保不超出视窗
        x = event.x_root
        y = event.y_root
        # 获取屏幕尺寸
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        # 使用更保守的菜单大小估算值，确保菜单完全显示
        menu_width = 200  # 增加宽度估算，确保足够空间
        menu_height = 150  # 增加高度估算，确保足够空间
        # 调整位置，确保菜单完全显示
        # 水平方向调整
        if x + menu_width > screen_width:
            x = max(0, screen_width - menu_width)  # 确保x不小于0
        # 垂直方向调整
        if y + menu_height > screen_height:
            y = max(0, screen_height - menu_height)  # 确保y不小于0
        # 显示菜单
        try:
            context_menu.tk_popup(x, y, 0)
        finally:
            context_menu.grab_release()

    def refresh_selected_device(self, item):
        """
        刷新选中设备的状态
        参数:
            item: 选中的项目
        """
        # 获取设备信息
        values = self.projector_tree.item(item, "values")
        if not values:
            return
        name = values[0]
        ip = values[1]
        # 查找对应的设备对象
        projector = self.device_manager.get_projector(ip)
        if projector:
            # 显示加载提示
            self.status_var.set(f"正在刷新设备状态: {name} ({ip})...")
            # 异步更新设备状态
            def update_status():
                try:
                    # 执行状态更新
                    async def update():
                        await self.device_manager.update_projector_status(projector)
                    self.loop.run_until_complete(update())
                    # 更新UI
                    self.fill_projector_tree()
                    # 显示成功提示
                    self.status_var.set(f"设备状态已刷新: {name} ({ip})")
                    # 3秒后清空状态
                    self.root.after(3000, lambda: self.status_var.set("就绪"))
                except Exception as e:
                    error_msg = f"刷新设备状态失败: {e}"
                    self.status_var.set(error_msg)
                    self.log(error_msg)
                    # 3秒后清空状态
                    self.root.after(3000, lambda: self.status_var.set("就绪"))
            # 在新线程中执行
            threading.Thread(target=update_status, daemon=True).start()

    def remote_control_device(self, item, action):
        """
        远程控制设备（开机/关机）
        参数:
            item: 选中的项目
            action: 操作类型 ("on" 或 "off")
        """
        # 获取设备信息
        values = self.projector_tree.item(item, "values")
        if not values:
            return
        name = values[0]
        ip = values[1]
        # 查找对应的设备对象
        projector = self.device_manager.get_projector(ip)
        if projector:
            # 显示操作提示
            action_text = "开机" if action == "on" else "关机"
            self.status_var.set(f"正在远程{action_text}: {name} ({ip})...")
            # 异步执行控制操作
            async def control_device():
                try:
                    if action == "on":
                        await PJLinkClient.power_on(ip, projector.password)
                    else:
                        await PJLinkClient.power_off(ip, projector.password)
                    # 操作成功，更新状态
                    self.ui_queue.put(lambda: self.status_var.set(f"远程{action_text}成功: {name} ({ip})"))
                    # 刷新设备状态
                    await self.device_manager.update_projector_status(projector)
                    self.ui_queue.put(lambda: self.fill_projector_tree())
                    # 3秒后清空状态
                    self.ui_queue.put(lambda: self.root.after(3000, lambda: self.status_var.set("就绪")))
                except Exception as e:
                    error_msg = f"远程{action_text}失败: {e}"
                    self.ui_queue.put(lambda: self.status_var.set(error_msg))
                    self.log(error_msg)
                    # 3秒后清空状态
                    self.ui_queue.put(lambda: self.root.after(3000, lambda: self.status_var.set("就绪")))
            # 在后台线程中执行异步操作
            def control_thread():
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                try:
                    loop.run_until_complete(control_device())
                finally:
                    loop.close()
            threading.Thread(target=control_thread, daemon=True).start()

    def add_projector(self):
        """
        添加设备
        """
        dialog = AddProjectorDialog(self.root)
        self.root.wait_window(dialog)
        if dialog.result:
            try:
                # 创建新设备
                proj = Projector(
                    dialog.result["name"],
                    dialog.result["ip"],
                    dialog.result["password"]
                )
                # 添加到设备管理器
                if self.device_manager.add_projector(proj):
                    # 保存并刷新列表
                    self.save_projectors()
                    self.fill_projector_tree()
                    self.update_device_count()
                    self.log(f"添加设备: {proj.name} ({proj.ip})")
                    messagebox.showinfo("成功", f"设备 {proj.name} 添加成功")
                    # 在后台线程中获取状态，避免阻塞主线程
                    def update_status_thread():
                        try:
                            async def update_status():
                                await self.device_manager.update_projector_status(proj)
                            self.loop.run_until_complete(update_status())
                            # 更新UI
                            self.ui_queue.put(lambda: self.fill_projector_tree())
                            self.ui_queue.put(lambda: self.log(f"设备状态已更新: {proj.name} ({proj.ip})") if proj.status != "未知" else None)
                        except Exception as e:
                            self.log(f"获取设备状态失败: {e}")
                    threading.Thread(target=update_status_thread, daemon=True).start()
                else:
                    messagebox.showerror("错误", "设备IP已存在")
            except Exception as e:
                self.log(f"添加设备失败: {e}")
                messagebox.showerror("错误", f"添加设备失败: {e}")

    def edit_projector(self):
        """
        编辑设备
        """
        selected_item = self.projector_tree.selection()
        if not selected_item:
            messagebox.showinfo("提示", "请先选择要编辑的设备")
            return
        item = selected_item[0]
        values = self.projector_tree.item(item, "values")
        name = values[0]
        ip = values[1]
        # 找到对应的设备
        projector = self.device_manager.get_projector(ip)
        if not projector:
            messagebox.showerror("错误", "未找到设备")
            return
        # 创建编辑对话框
        dialog = EditProjectorDialog(self.root, projector)
        self.root.wait_window(dialog)
        if dialog.result:
            try:
                # 更新设备信息
                projector.name = dialog.result["name"]
                projector.ip = dialog.result["ip"]
                projector.password = dialog.result["password"]
                self.device_manager.update_projector(projector)
                self.save_projectors()
                self.fill_projector_tree()
                self.log(f"更新设备: {projector.name} ({projector.ip})")
                messagebox.showinfo("成功", f"设备 {projector.name} 更新成功")
                # 在后台线程中获取状态，避免阻塞主线程
                def update_status_thread():
                    try:
                        async def update_status():
                            await self.device_manager.update_projector_status(projector)
                        self.loop.run_until_complete(update_status())
                        # 更新UI
                        self.ui_queue.put(lambda: self.fill_projector_tree())
                        self.ui_queue.put(lambda: self.log(f"设备状态已更新: {projector.name} ({projector.ip})") if projector.status != "未知" else None)
                    except Exception as e:
                        self.log(f"获取设备状态失败: {e}")
                threading.Thread(target=update_status_thread, daemon=True).start()
            except Exception as e:
                self.log(f"更新设备失败: {e}")
                messagebox.showerror("错误", f"更新设备失败: {e}")

    def delete_projector(self):
        """
        删除设备
        """
        selected_items = self.projector_tree.selection()
        if not selected_items:
            messagebox.showinfo("提示", "请先选择要删除的设备")
            return
        if messagebox.askyesno("确认", f"确定要删除选中的 {len(selected_items)} 台设备吗？"):
            try:
                deleted_count = 0
                for item in selected_items:
                    values = self.projector_tree.item(item, "values")
                    name = values[0]
                    ip = values[1]
                    # 找到并删除设备
                    if self.device_manager.delete_projector(ip):
                        deleted_count += 1
                        self.log(f"删除设备: {name} ({ip})")
                self.save_projectors()
                self.fill_projector_tree()
                self.update_device_count()
                messagebox.showinfo("成功", f"已删除 {deleted_count} 台设备")
            except Exception as e:
                self.log(f"删除设备失败: {e}")
                messagebox.showerror("错误", f"删除设备失败: {e}")

    def refresh_status(self):
        """
        刷新设备状态
        """
        selected_items = self.projector_tree.selection()
        projectors_to_update = []
        if selected_items:
            # 刷新选中设备
            for item in selected_items:
                values = self.projector_tree.item(item, "values")
                ip = values[1]
                projector = self.device_manager.get_projector(ip)
                if projector:
                    projectors_to_update.append(projector)
        else:
            # 刷新所有设备
            projectors_to_update = self.device_manager.get_all_projectors()
        
        if not projectors_to_update:
            messagebox.showinfo("提示", "没有设备需要刷新")
            return
        
        # 显示进度条
        self.show_progress(len(projectors_to_update), "正在刷新设备状态...")
        
        # 异步更新状态
        async def update_all_status():
            updated_count = 0
            total_count = len(projectors_to_update)
            for i, projector in enumerate(projectors_to_update):
                try:
                    await self.device_manager.update_projector_status(projector)
                    updated_count += 1
                    # 通过UI队列更新进度
                    self.ui_queue.put(lambda i=i, updated_count=updated_count, total_count=total_count:
                                     self.update_progress(i + 1, f"正在刷新设备状态... {updated_count}/{total_count}"))
                except Exception as e:
                    self.log(f"刷新设备状态失败: {projector.name} - {e}")
                    # 通过UI队列更新进度
                    self.ui_queue.put(lambda i=i, updated_count=updated_count, total_count=total_count:
                                     self.update_progress(i + 1, f"正在刷新设备状态... {updated_count}/{total_count} (部分失败)"))
            return updated_count, total_count
        
        def refresh_thread():
            try:
                updated_count, total_count = self.loop.run_until_complete(update_all_status())
                # 通过UI队列更新UI
                self.ui_queue.put(lambda: self.fill_projector_tree())
                self.ui_queue.put(lambda: self.hide_progress(f"已刷新 {updated_count}/{total_count} 台设备状态"))
            except Exception as e:
                error_msg = f"刷新设备状态失败: {e}"
                self.log(error_msg)
                self.ui_queue.put(lambda: self.hide_progress())
                self.ui_queue.put(lambda: self.show_error_message(error_msg))
        
        threading.Thread(target=refresh_thread, daemon=True).start()

    def control(self, action):
        """
        控制设备电源
        参数:
            action: 操作类型 ("on" 或 "off")
        """
        selected_items = self.projector_tree.selection()
        if not selected_items:
            messagebox.showinfo("提示", "请先选择要控制的设备")
            return
        
        action_text = "开机" if action == "on" else "关机"
        if not messagebox.askyesno("确认", f"确定要{action_text}选中的 {len(selected_items)} 台设备吗？"):
            return
        
        # 显示操作反馈
        self.status_var.set(f"正在{action_text}...")
        
        # 执行电源控制
        def control_thread():
            selected_projectors = []
            for item in selected_items:
                values = self.projector_tree.item(item, "values")
                ip = values[1]
                projector = self.device_manager.get_projector(ip)
                if projector:
                    selected_projectors.append(projector)
            
            if not selected_projectors:
                self.status_var.set("未找到选中的投影机")
                self.root.after(3000, lambda: self.status_var.set("就绪"))
                return
            
            # 使用TaskActionManager的批量执行方法
            async def execute_control():
                results = await TaskActionManager.execute_actions_batch(
                    action_text,
                    selected_projectors
                )
                return results
            
            try:
                results = self.loop.run_until_complete(execute_control())
                # 分析执行结果
                success_count = 0
                failure_count = 0
                error_messages = []
                for result in results:
                    if result["status"] == "成功":
                        success_count += 1
                        self.log(f"已{action_text}: {result['name']}")
                    else:
                        failure_count += 1
                        error_msg = f"{action_text}失败: {result['name']} - {result['error']}"
                        error_messages.append(error_msg)
                        self.log(error_msg)
                # 控制完成后刷新状态
                self.refresh_status()
                # 显示执行结果
                if failure_count == 0:
                    self.status_var.set(f"{action_text}成功: {success_count}台设备")
                elif success_count == 0:
                    self.status_var.set(f"{action_text}失败: 所有设备")
                    # 显示详细错误信息
                    if error_messages:
                        error_details = "\n".join(error_messages[:3])  # 只显示前3个错误
                        if len(error_messages) > 3:
                            error_details += f"\n...等{len(error_messages) - 3}个错误"
                        messagebox.showerror(f"{action_text}失败", f"所有设备{action_text}失败:\n\n{error_details}")
                else:
                    self.status_var.set(f"{action_text}部分成功: {success_count}/{len(results)}台设备")
                    # 显示部分失败信息
                    if error_messages:
                        error_details = "\n".join(error_messages[:3])
                        if len(error_messages) > 3:
                            error_details += f"\n...等{len(error_messages) - 3}个错误"
                        messagebox.showwarning(f"{action_text}部分失败", f"部分设备{action_text}失败:\n\n{error_details}")
                # 3秒后清空状态
                self.root.after(3000, lambda: self.status_var.set("就绪"))
            except Exception as e:
                # 显示失败反馈
                error_msg = f"{action_text}失败: {e}"
                self.status_var.set(error_msg)
                self.log(error_msg)
                # 3秒后清空状态
                self.root.after(3000, lambda: self.status_var.set("就绪"))
        
        # 在新线程中执行
        threading.Thread(target=control_thread, daemon=True).start()

    def toggle_select_all(self):
        """
        全选/取消全选
        """
        if self.select_all_var.get():
            self.projector_tree.selection_set(self.projector_tree.get_children())
        else:
            self.projector_tree.selection_remove(self.projector_tree.get_children())
        # 刷新列表以更新复选框状态
        self.fill_projector_tree()

    def on_checkbox_toggle(self, ip, var):
        """
        处理复选框点击事件
        """
        if var.get():
            self.projector_tree.selection_add(ip)
        else:
            self.projector_tree.selection_remove(ip)
        # 不需要刷新整个列表，直接更新选择状态即可

    def on_treeview_click(self, event):
        """
        处理树形视图点击事件
        """
        # 获取点击的列和项
        region = self.projector_tree.identify_region(event.x, event.y)
        if region == "heading":
            # 点击表头，不处理
            return
        item = self.projector_tree.identify_row(event.y)
        column = self.projector_tree.identify_column(event.x)
        if column == '#1':  # 选择列
            if item:
                # 切换选择状态
                if item in self.projector_tree.selection():
                    self.projector_tree.selection_remove(item)
                else:
                    # 添加到选择，支持多选
                    self.projector_tree.selection_add(item)
                # 刷新列表以更新复选框状态
                self.fill_projector_tree()

    def update_device_count(self):
        """
        更新设备计数
        """
        count = self.device_manager.count_projectors()
        self.device_count_var.set(f"设备数量: {count}")

    def refresh_projector_list(self):
        """
        刷新设备列表，确保显示最新的设备状态和任务绑定关系
        """
        # 保存当前选择状态
        selected_items = self.projector_tree.selection()
        selected_ips = list(selected_items)
        
        # 填充设备列表
        self.fill_projector_tree()
        
        # 恢复选择状态
        if selected_ips:
            for ip in selected_ips:
                if ip in self.projector_tree.get_children():
                    self.projector_tree.selection_add(ip)

    def fill_projector_tree(self):
        """
        填充设备列表
        """
        # 保存当前选择状态
        selected_ips = self.projector_tree.selection()
        
        # 清理复选框引用
        if hasattr(self, 'checkboxes'):
            for checkbox in self.checkboxes.values():
                checkbox.destroy()
            self.checkboxes.clear()
        # 清空现有列表
        for item in self.projector_tree.get_children():
            self.projector_tree.delete(item)
        # 添加设备
        for projector in self.device_manager.get_all_projectors():
            # 生成状态预警信息
            alert = "正常"
            tags = []
            
            # 检查光源时长预警
            if hasattr(projector, 'lamp_hours'):
                if projector.lamp_hours >= 3000:
                    alert = "光源接近寿命极限"
                    tags.append('critical')
                elif projector.lamp_hours >= 2000:
                    alert = "光源寿命警告"
                    tags.append('warning')
            
            # 检查设备状态
            if hasattr(projector, 'status'):
                if projector.status == "错误":
                    alert = "设备错误"
                    tags.append('critical')
                elif projector.status == "冷却":
                    alert = "设备冷却中"
                    tags.append('warning')
            
            # 检查是否被选中
            is_selected = projector.ip in selected_ips
            
            # 获取设备已绑定的任务列表
            tasks = self.scheduler.get_tasks_for_projector(projector.ip)
            task_names = [task.name for task in tasks]
            task_display = ', '.join(task_names) if task_names else '未绑定'
            
            # 插入设备信息，使用设备IP作为iid
            item = self.projector_tree.insert('', tk.END, iid=projector.ip, values=(
                ' ' if is_selected else ' ',
                projector.name,
                projector.ip,
                projector.status,
                projector.signal_source,
                projector.lamp_hours,
                task_display,
                alert
            ), tags=tags)
            
            # 在选择列添加真正的复选框
            if item:
                try:
                    # 获取行的坐标
                    bbox = self.projector_tree.bbox(item, '#1')
                    if bbox and len(bbox) == 4:
                        x, y, width, height = bbox
                        # 创建复选框变量
                        var = tk.BooleanVar(value=is_selected)
                        # 创建复选框
                        checkbox = ttk.Checkbutton(
                            self.projector_tree,
                            variable=var,
                            command=lambda ip=projector.ip, var=var: self.on_checkbox_toggle(ip, var)
                        )
                        # 放置复选框，设置为固定大小的方形
                        checkbox.place(x=x + 5, y=y + 2, width=20, height=20)
                        # 存储复选框引用，以便后续更新
                        if not hasattr(self, 'checkboxes'):
                            self.checkboxes = {}
                        self.checkboxes[projector.ip] = checkbox
                except Exception:
                    # 如果获取坐标失败，跳过复选框创建
                    pass
        
        # 恢复选择状态
        for ip in selected_ips:
            if ip in self.projector_tree.get_children():
                self.projector_tree.selection_add(ip)
        
        # 更新设备计数
        self.update_device_count()

    def add_task(self):
        """
        添加任务
        """
        dialog = AddTaskDialog(self.root)
        self.root.wait_window(dialog)
        if dialog.result:
            try:
                # 创建新任务
                task = ScheduledTask(
                    dialog.result["name"],
                    dialog.result["time_points"],
                    dialog.result["days"],
                    dialog.result["enabled"],
                    dialog.result["priority"]
                )
                # 添加到调度器
                self.scheduler.add_task(task)
                # 刷新任务列表
                self.fill_task_tree()
                self.log(f"添加任务: {task.name}")
                messagebox.showinfo("成功", f"任务 {task.name} 添加成功")
            except Exception as e:
                self.log(f"添加任务失败: {e}")
                messagebox.showerror("错误", f"添加任务失败: {e}")

    def edit_task(self):
        """
        编辑任务
        """
        selected_item = self.task_tree.selection()
        if not selected_item:
            messagebox.showinfo("提示", "请先选择要编辑的任务")
            return
        item = selected_item[0]
        values = self.task_tree.item(item, "values")
        task_name = values[0]
        # 找到对应的任务
        task = self.scheduler.get_task(task_name)
        if not task:
            messagebox.showerror("错误", "未找到任务")
            return
        # 创建编辑对话框
        dialog = EditTaskDialog(self.root, task)
        self.root.wait_window(dialog)
        if dialog.result:
            try:
                # 创建新的任务对象（因为任务结构已更改）
                new_task = ScheduledTask(
                    dialog.result["name"],
                    dialog.result["time_points"],
                    dialog.result["days"],
                    dialog.result["enabled"],
                    dialog.result["priority"]
                )
                # 更新任务
                self.scheduler.update_task(new_task)
                # 刷新任务列表
                self.fill_task_tree()
                self.log(f"更新任务: {new_task.name}")
                messagebox.showinfo("成功", f"任务 {new_task.name} 更新成功")
            except Exception as e:
                self.log(f"更新任务失败: {e}")
                messagebox.showerror("错误", f"更新任务失败: {e}")

    def delete_task(self):
        """
        删除任务
        """
        selected_items = self.task_tree.selection()
        if not selected_items:
            messagebox.showinfo("提示", "请先选择要删除的任务")
            return
        if messagebox.askyesno("确认", f"确定要删除选中的 {len(selected_items)} 个任务吗？"):
            try:
                deleted_count = 0
                for item in selected_items:
                    values = self.task_tree.item(item, "values")
                    task_name = values[0]
                    # 删除任务
                    self.scheduler.delete_task(task_name)
                    deleted_count += 1
                    self.log(f"删除任务: {task_name}")
                # 刷新任务列表
                self.fill_task_tree()
                messagebox.showinfo("成功", f"已删除 {deleted_count} 个任务")
            except Exception as e:
                self.log(f"删除任务失败: {e}")
                messagebox.showerror("错误", f"删除任务失败: {e}")

    def execute_task_now(self):
        """
        立即执行任务
        """
        selected_item = self.task_tree.selection()
        if not selected_item:
            messagebox.showinfo("提示", "请先选择要执行的任务")
            return
        item = selected_item[0]
        values = self.task_tree.item(item, "values")
        task_name = values[0]
        # 找到对应的任务
        task = self.scheduler.get_task(task_name)
        if not task:
            messagebox.showerror("错误", "未找到任务")
            return
        
        if not task.time_points:
            messagebox.showinfo("提示", "该任务没有设置时间点，无法执行")
            return
        
        if not messagebox.askyesno("确认", f"确定要立即执行任务 {task.name} 吗？"):
            return
        
        # 显示执行反馈
        self.status_var.set(f"正在执行任务: {task.name}...")
        
        # 执行任务
        def execute_thread():
            try:
                # 执行任务的所有时间点
                async def execute():
                    for time_point in task.time_points:
                        await self.scheduler.execute_task(task, time_point)
                        # 每个时间点执行后暂停1秒
                        await asyncio.sleep(1)
                self.loop.run_until_complete(execute())
                # 显示执行结果
                self.status_var.set(f"任务执行完成: {task.name}")
                self.log(f"立即执行任务: {task.name}")
                # 3秒后清空状态
                self.root.after(3000, lambda: self.status_var.set("就绪"))
            except Exception as e:
                error_msg = f"执行任务失败: {e}"
                self.status_var.set(error_msg)
                self.log(error_msg)
                # 3秒后清空状态
                self.root.after(3000, lambda: self.status_var.set("就绪"))
        
        # 在新线程中执行
        threading.Thread(target=execute_thread, daemon=True).start()

    def bind_task_to_projector(self):
        """
        绑定计划任务到投影机
        """
        selected_items = self.projector_tree.selection()
        if not selected_items:
            messagebox.showinfo("提示", "请先选择要绑定任务的投影机")
            return
        
        # 获取所有计划任务
        all_tasks = self.scheduler.get_all_tasks()
        if not all_tasks:
            messagebox.showinfo("提示", "暂无计划任务，请先创建任务")
            return
        
        # 计算选中的设备数量
        selected_count = len(selected_items)
        
        # 创建绑定对话框
        dialog = tk.Toplevel(self.root)
        dialog.title("绑定计划任务")
        dialog.geometry("600x500")
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()
        
        # 居中显示
        parent_x = self.root.winfo_rootx()
        parent_y = self.root.winfo_rooty()
        parent_width = self.root.winfo_width()
        parent_height = self.root.winfo_height()
        dialog_width = 600
        dialog_height = 500
        x = parent_x + (parent_width - dialog_width) // 2
        y = parent_y + (parent_height - dialog_height) // 2
        dialog.geometry(f"{dialog_width}x{dialog_height}+{x}+{y}")
        
        # 主框架 - 使用pack布局，确保所有组件都能正确显示
        main_frame = ttk.Frame(dialog, padding=20)
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # 操作按钮（先定义，使用side=tk.BOTTOM确保显示在底部）
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(fill=tk.X, pady=10, side=tk.BOTTOM)
        
        # 批量选择状态
        status_frame = ttk.LabelFrame(main_frame, text="批量选择状态", padding=10)
        status_frame.pack(fill=tk.X, pady=5)
        status_label = ttk.Label(status_frame, text=f"已选择 {selected_count} 台投影机")
        status_label.pack(fill=tk.X, expand=True)
        
        # 选择任务
        task_frame = ttk.LabelFrame(main_frame, text="计划任务列表", padding=10)
        task_frame.pack(fill=tk.X, pady=5)
        
        # 创建任务列表容器
        task_list_frame = ttk.Frame(task_frame, height=100)
        task_list_frame.pack(fill=tk.BOTH, expand=True)
        task_list_frame.pack_propagate(False)  # 防止子组件改变框架大小
        
        # 创建水平框架放置任务项
        task_items_frame = ttk.Frame(task_list_frame)
        task_items_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # 存储任务复选框变量
        task_vars = {}
        task_checkboxes = {}
        
        # 获取已绑定的任务信息
        def get_bound_tasks(ip):
            tasks = self.scheduler.get_tasks_for_projector(ip)
            return [task.name for task in tasks]
        
        # 检查任务是否已绑定到所有选中的设备
        def is_task_bound_to_all(task_name):
            for item in selected_items:
                values = self.projector_tree.item(item, "values")
                if len(values) > 2:
                    ip = values[2]
                    bound_tasks = get_bound_tasks(ip)
                    if task_name not in bound_tasks:
                        return False
            return True
        
        # 检查任务是否已绑定到任何选中的设备
        def is_task_bound_to_any(task_name):
            for item in selected_items:
                values = self.projector_tree.item(item, "values")
                if len(values) > 2:
                    ip = values[2]
                    bound_tasks = get_bound_tasks(ip)
                    if task_name in bound_tasks:
                        return True
            return False
        
        # 添加任务复选框（水平排列）
        for task in all_tasks:
            task_name = task.name
            # 检查任务是否已绑定
            is_bound = is_task_bound_to_all(task_name)
            # 创建复选框变量
            var = tk.BooleanVar(value=is_bound)
            task_vars[task_name] = var
            
            # 创建任务项框架
            task_item_frame = ttk.Frame(task_items_frame)
            task_item_frame.pack(side=tk.LEFT, padx=10, pady=5, anchor=tk.NW)
            
            # 创建复选框
            checkbox = ttk.Checkbutton(
                task_item_frame, 
                variable=var,
                text=task_name,
                style='Task.TCheckbutton'
            )
            checkbox.pack(side=tk.LEFT, anchor=tk.W)
            task_checkboxes[task_name] = checkbox
            
            # 添加绑定状态指示器
            if is_task_bound_to_any(task_name):
                status_label = ttk.Label(
                    task_item_frame, 
                    text="已绑定" if is_bound else "部分绑定",
                    font=('', 8),
                    foreground="#666666"
                )
                status_label.pack(side=tk.LEFT, padx=5)
        
        # 操作说明
        info_frame = ttk.LabelFrame(main_frame, text="操作说明", padding=10)
        info_frame.pack(fill=tk.X, pady=5)
        
        # 绑定按钮
        def on_bind():
            # 获取选中的任务
            selected_tasks = [task_name for task_name, var in task_vars.items() if var.get()]
            
            if not selected_tasks:
                # 确认是否要解除所有绑定
                if messagebox.askyesno("确认", "未选择任何任务，是否要解除所有已绑定的任务？"):
                    # 解除所有绑定
                    for item in selected_items:
                        values = self.projector_tree.item(item, "values")
                        if len(values) > 2:
                            ip = values[2]
                            projector = self.device_manager.get_projector(ip)
                            if projector:
                                # 解除所有任务绑定
                                for task_name in task_vars:
                                    self.scheduler.dissociate_projector_from_task(ip, task_name)
                                self.log(f"已解除投影机 {projector.name} ({ip}) 的所有任务绑定")
                    messagebox.showinfo("成功", f"已解除选中投影机的所有任务绑定")
                else:
                    return
            else:
                # 绑定/解除绑定任务
                bind_count = 0
                unbind_count = 0
                
                for item in selected_items:
                    values = self.projector_tree.item(item, "values")
                    if len(values) > 2:
                        ip = values[2]
                        projector = self.device_manager.get_projector(ip)
                        if projector:
                            # 获取当前绑定的任务
                            current_bound_tasks = get_bound_tasks(ip)
                            
                            # 处理每个任务
                            for task_name, var in task_vars.items():
                                is_selected = var.get()
                                if is_selected and task_name not in current_bound_tasks:
                                    # 绑定新任务
                                    self.scheduler.associate_projector_with_task(ip, task_name)
                                    bind_count += 1
                                    self.log(f"已将任务 {task_name} 绑定到投影机 {projector.name} ({ip})")
                                elif not is_selected and task_name in current_bound_tasks:
                                    # 解除绑定
                                    self.scheduler.dissociate_projector_from_task(ip, task_name)
                                    unbind_count += 1
                                    self.log(f"已解除任务 {task_name} 与投影机 {projector.name} ({ip}) 的绑定")
                
                # 显示操作结果
                result_message = []
                if bind_count > 0:
                    result_message.append(f"绑定了 {bind_count} 个任务")
                if unbind_count > 0:
                    result_message.append(f"解除了 {unbind_count} 个任务")
                if result_message:
                    messagebox.showinfo("成功", "已完成操作：" + "，".join(result_message))
                else:
                    messagebox.showinfo("提示", "未进行任何操作")
            
            # 更新设备列表，显示新的任务绑定状态，并保持选择状态
            self.refresh_projector_list()
            dialog.destroy()
        
        # 右侧按钮容器
        right_buttons = ttk.Frame(button_frame)
        right_buttons.pack(side=tk.RIGHT, padx=5)
        
        # 确定按钮
        ttk.Button(right_buttons, text="绑定", command=on_bind, style='Accent.TButton').pack(side=tk.LEFT, padx=5)
        
        # 取消按钮
        ttk.Button(right_buttons, text="取消", command=dialog.destroy).pack(side=tk.LEFT, padx=5)

    def view_projector_tasks(self):
        """
        查看投影机绑定的计划任务
        """
        selected_items = self.projector_tree.selection()
        if not selected_items:
            messagebox.showinfo("提示", "请先选择要查看任务的投影机")
            return
        
        item = selected_items[0]
        values = self.projector_tree.item(item, "values")
        name = values[0]
        ip = values[1]
        
        # 获取投影机关联的任务
        associated_tasks = self.scheduler.get_tasks_for_projector(ip)
        
        # 创建查看对话框
        dialog = tk.Toplevel(self.root)
        dialog.title(f"{name} 的计划任务")
        dialog.geometry("500x300")
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()
        
        # 居中显示
        parent_x = self.root.winfo_rootx()
        parent_y = self.root.winfo_rooty()
        parent_width = self.root.winfo_width()
        parent_height = self.root.winfo_height()
        dialog_width = 500
        dialog_height = 300
        x = parent_x + (parent_width - dialog_width) // 2
        y = parent_y + (parent_height - dialog_height) // 2
        dialog.geometry(f"{dialog_width}x{dialog_height}+{x}+{y}")
        
        # 主框架
        main_frame = ttk.Frame(dialog, padding=20)
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # 任务列表
        if associated_tasks:
            task_list_frame = ttk.LabelFrame(main_frame, text="绑定的计划任务", padding=10)
            task_list_frame.pack(fill=tk.BOTH, expand=True, pady=10)
            
            # 创建树形视图
            columns = ('name', 'enabled', 'priority', 'time_points')
            task_tree = ttk.Treeview(task_list_frame, columns=columns, show='headings')
            # 设置列标题
            task_tree.heading('name', text='任务名称')
            task_tree.heading('enabled', text='是否启用')
            task_tree.heading('priority', text='优先级')
            task_tree.heading('time_points', text='时间点数量')
            # 设置列宽
            task_tree.column('name', width=150)
            task_tree.column('enabled', width=80)
            task_tree.column('priority', width=80)
            task_tree.column('time_points', width=100)
            # 添加滚动条
            scrollbar = ttk.Scrollbar(task_list_frame, orient=tk.VERTICAL, command=task_tree.yview)
            task_tree.configure(yscroll=scrollbar.set)
            scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
            task_tree.pack(fill=tk.BOTH, expand=True)
            
            # 添加任务数据
            for task in associated_tasks:
                task_tree.insert('', tk.END, values=(
                    task.name,
                    "是" if task.enabled else "否",
                    task.priority,
                    len(task.time_points)
                ))
            
            # 解绑按钮
            def on_unbind():
                selected_task_items = task_tree.selection()
                if not selected_task_items:
                    messagebox.showinfo("提示", "请先选择要解绑的任务")
                    return
                
                for item in selected_task_items:
                    task_values = task_tree.item(item, "values")
                    task_name = task_values[0]
                    # 解绑任务
                    self.scheduler.dissociate_projector_from_task(ip, task_name)
                    self.log(f"已从投影机 {name} ({ip}) 解绑任务 {task_name}")
                
                messagebox.showinfo("成功", "已解绑选中的任务")
                dialog.destroy()
            
            # 解绑按钮
            unbind_button = ttk.Button(main_frame, text="解绑选中任务", command=on_unbind)
            unbind_button.pack(side=tk.RIGHT, padx=5, pady=10)
        else:
            # 无任务提示
            no_task_frame = ttk.Frame(main_frame)
            no_task_frame.pack(fill=tk.BOTH, expand=True)
            ttk.Label(no_task_frame, text="该投影机未绑定任何计划任务", font=('Arial', 12)).pack(expand=True)
        
        # 关闭按钮
        close_button = ttk.Button(main_frame, text="关闭", command=dialog.destroy)
        close_button.pack(side=tk.RIGHT, padx=5, pady=10)

    def fill_task_tree(self):
        """
        填充任务列表
        """
        # 清空现有列表
        for item in self.task_tree.get_children():
            self.task_tree.delete(item)
        # 添加任务
        for task in self.scheduler.get_all_tasks():
            # 格式化执行天数
            days_map = {0: "周一", 1: "周二", 2: "周三", 3: "周四", 4: "周五", 5: "周六", 6: "周日"}
            days_text = ", ".join([days_map.get(day, str(day)) for day in task.days])
            # 计算下次执行时间
            next_execution = self.calculate_next_execution(task)
            # 获取第一个时间点的信息（如果有）
            if task.time_points:
                first_time_point = task.time_points[0]
                action = first_time_point.action
                signal_source = first_time_point.signal_source
                mute_type = first_time_point.mute_type
                volume = first_time_point.volume
                time_str = first_time_point.time
                # 如果有多个时间点，在时间字符串后添加提示
                if len(task.time_points) > 1:
                    time_str += f" (等{len(task.time_points)}个时间点)"
            else:
                action = "无"
                signal_source = "N/A"
                mute_type = "N/A"
                volume = 0
                time_str = "无"
            # 添加任务
            self.task_tree.insert('', tk.END, values=(
                task.name,
                action,
                signal_source,
                mute_type,
                volume,
                time_str,
                days_text,
                "是" if task.enabled else "否",
                task.last_executed or "从未",
                next_execution
            ))

    def calculate_next_execution(self, task):
        """
        计算下次执行时间
        参数:
            task: 任务对象
        返回:
            str: 下次执行时间
        """
        if not task.enabled:
            return "已禁用"
        
        # 简化的下次执行时间计算
        return "计算中"

    def create_system_tray(self):
        """
        创建系统托盘
        """
        try:
            logger.info("开始创建系统托盘...")
            # 检查是否已经创建了系统托盘
            if hasattr(self, 'tray') and self.tray:
                logger.info("系统托盘已存在，跳过创建")
                return
            
            # 获取图标路径
            icon_path = resource_path("icon.ico")
            logger.info(f"图标路径: {icon_path}")
            if not os.path.exists(icon_path):
                logger.warning(f"图标文件不存在: {icon_path}")
                icon_path = None
            else:
                logger.info("图标文件存在")
            
            # 创建系统托盘
            logger.info("正在创建SystemTray实例...")
            self.tray = SystemTray(self.root, icon_path, "Projector Controller")
            logger.info("系统托盘创建成功")
        except Exception as e:
            error_msg = f"创建系统托盘失败: {e}"
            logger.error(error_msg)
            logger.error(traceback.format_exc())
            self.log(error_msg)

    def start_status_notifier(self):
        """
        启动状态通知服务
        """
        if not self.notifier_running:
            self.notifier_running = True
            self.notifier_thread = threading.Thread(target=self.status_notifier_loop, daemon=True)
            self.notifier_thread.start()
            self.log("状态通知服务已启动")

    def status_notifier_loop(self):
        """
        状态通知服务主循环
        """
        while self.notifier_running:
            try:
                # 每5分钟检查一次状态
                time.sleep(300)
                if not self.notifier_running:
                    break
                # 检查设备状态
                async def check_status():
                    for projector in self.device_manager.get_all_projectors():
                        await self.device_manager.update_projector_status(projector)
                    # 更新UI
                    self.ui_queue.put(lambda: self.fill_projector_tree())
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                loop.run_until_complete(check_status())
                loop.close()
            except Exception as e:
                self.log(f"状态通知服务异常: {e}")
                # 异常情况下睡眠更长时间
                time.sleep(60)

    def start_pool_cleanup_task(self):
        """
        启动连接池清理任务
        """
        self.pool_cleanup_running = True
        self.pool_cleanup_thread = threading.Thread(target=self.pool_cleanup_loop, daemon=True)
        self.pool_cleanup_thread.start()
        self.log("连接池清理任务已启动")

    def pool_cleanup_loop(self):
        """
        连接池清理任务主循环
        """
        while self.pool_cleanup_running:
            try:
                # 每60秒清理一次连接池
                time.sleep(60)
                if not self.pool_cleanup_running:
                    break
                # 执行连接池清理
                async def cleanup():
                    await PJLinkClient.cleanup_pool()
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                loop.run_until_complete(cleanup())
                loop.close()
            except Exception as e:
                self.log(f"连接池清理任务异常: {e}")
                # 异常情况下睡眠更长时间
                time.sleep(60)

    def log(self, message):
        """
        记录日志
        参数:
            message: 日志消息
        """
        logger.info(message)
