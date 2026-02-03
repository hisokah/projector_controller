import tkinter as tk
from tkinter import ttk, messagebox
from typing import Dict, Optional, Any, List

from ..utils.font_manager import get_font_manager
from ..core.task_scheduler import TaskTimePoint


class BaseTaskDialog(tk.Toplevel):
    """任务对话框基类"""
    def __init__(self, parent, title: str, width: int = 600, height: int = 600):
        """
        初始化任务对话框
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
        self.time_points = []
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
        
        # 保存计划按钮
        ttk.Button(right_buttons, text="保存计划", command=self.on_ok).pack(side=tk.LEFT, padx=5)
        
        # 取消按钮
        ttk.Button(right_buttons, text="取消", command=self.on_cancel).pack(side=tk.LEFT, padx=5)
        
        # 任务名称
        name_frame = ttk.Frame(main_frame)
        name_frame.pack(fill=tk.X, pady=5)
        ttk.Label(name_frame, text="任务名称:", width=10).pack(side=tk.LEFT)
        self.name_var = tk.StringVar()
        ttk.Entry(name_frame, textvariable=self.name_var, width=40).pack(side=tk.LEFT, fill=tk.X, expand=True)
        
        # 执行天数
        days_frame = ttk.LabelFrame(main_frame, text="执行天数", padding=10)
        days_frame.pack(fill=tk.X, pady=5)
        
        # 星期勾选框
        weekdays_frame = ttk.Frame(days_frame)
        weekdays_frame.pack(fill=tk.X, expand=True)
        
        # 周一到周日的勾选框
        self.days_vars = []
        weekdays = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
        
        for i, day in enumerate(weekdays):
            day_var = tk.BooleanVar(value=(i < 5))  # 默认勾选工作日
            self.days_vars.append(day_var)
            ttk.Checkbutton(weekdays_frame, text=day, variable=day_var).pack(side=tk.LEFT, padx=10, expand=True)
        
        # 优先级
        priority_frame = ttk.Frame(main_frame)
        priority_frame.pack(fill=tk.X, pady=5)
        ttk.Label(priority_frame, text="优先级:", width=10).pack(side=tk.LEFT)
        self.priority_var = tk.IntVar(value=5)
        ttk.Scale(priority_frame, from_=1, to=10, variable=self.priority_var, orient=tk.HORIZONTAL).pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.priority_label = ttk.Label(priority_frame, text="5", width=5)
        self.priority_label.pack(side=tk.LEFT, padx=5)
        # 绑定优先级变化事件
        self.priority_var.trace_add("write", self.update_priority_label)
        
        # 启用状态
        enable_frame = ttk.Frame(main_frame)
        enable_frame.pack(fill=tk.X, pady=5)
        ttk.Label(enable_frame, text="启用:", width=10).pack(side=tk.LEFT)
        self.enable_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(enable_frame, variable=self.enable_var).pack(side=tk.LEFT)
        
        # 时间点列表
        time_points_frame = ttk.LabelFrame(main_frame, text="时间点设置", padding=10)
        time_points_frame.pack(fill=tk.BOTH, pady=10)
        
        # 时间点树形视图
        columns = ('time', 'action', 'signal_source', 'mute_type', 'volume')
        self.time_points_tree = ttk.Treeview(time_points_frame, columns=columns, show='headings')
        # 设置列标题
        self.time_points_tree.heading('time', text='执行时间')
        self.time_points_tree.heading('action', text='操作')
        self.time_points_tree.heading('signal_source', text='信号源')
        self.time_points_tree.heading('mute_type', text='静音类型')
        self.time_points_tree.heading('volume', text='音量')
        # 设置列宽
        self.time_points_tree.column('time', width=100)
        self.time_points_tree.column('action', width=100)
        self.time_points_tree.column('signal_source', width=80)
        self.time_points_tree.column('mute_type', width=100)
        self.time_points_tree.column('volume', width=60)
        # 添加滚动条
        scrollbar = ttk.Scrollbar(time_points_frame, orient=tk.VERTICAL, command=self.time_points_tree.yview)
        self.time_points_tree.configure(yscroll=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.time_points_tree.pack(fill=tk.BOTH, expand=True)
        
        # 时间点操作按钮
        time_point_buttons = ttk.Frame(time_points_frame)
        time_point_buttons.pack(fill=tk.X, pady=5)
        ttk.Button(time_point_buttons, text="添加时间点", command=self.add_time_point).pack(side=tk.LEFT, padx=5)
        ttk.Button(time_point_buttons, text="编辑时间点", command=self.edit_time_point).pack(side=tk.LEFT, padx=5)
        ttk.Button(time_point_buttons, text="删除时间点", command=self.delete_time_point).pack(side=tk.LEFT, padx=5)
    
    def update_priority_label(self, *args):
        """
        更新优先级标签
        """
        self.priority_label.config(text=str(self.priority_var.get()))
    
    def add_time_point(self):
        """
        添加时间点
        """
        dialog = TimePointDialog(self)
        self.wait_window(dialog)
        if dialog.result:
            time_point = TaskTimePoint(
                dialog.result["time"],
                dialog.result["action"],
                dialog.result["signal_source"],
                dialog.result["mute_type"],
                dialog.result["volume"]
            )
            self.time_points.append(time_point)
            self.update_time_points_tree()
    
    def edit_time_point(self):
        """
        编辑时间点
        """
        selected_item = self.time_points_tree.selection()
        if not selected_item:
            messagebox.showinfo("提示", "请先选择要编辑的时间点")
            return
        item = selected_item[0]
        index = int(item)
        if 0 <= index < len(self.time_points):
            time_point = self.time_points[index]
            dialog = TimePointDialog(self, time_point)
            self.wait_window(dialog)
            if dialog.result:
                self.time_points[index] = TaskTimePoint(
                    dialog.result["time"],
                    dialog.result["action"],
                    dialog.result["signal_source"],
                    dialog.result["mute_type"],
                    dialog.result["volume"]
                )
                self.update_time_points_tree()
    
    def delete_time_point(self):
        """
        删除时间点
        """
        selected_item = self.time_points_tree.selection()
        if not selected_item:
            messagebox.showinfo("提示", "请先选择要删除的时间点")
            return
        item = selected_item[0]
        index = int(item)
        if 0 <= index < len(self.time_points):
            if messagebox.askyesno("确认", "确定要删除选中的时间点吗？"):
                del self.time_points[index]
                self.update_time_points_tree()
    
    def update_time_points_tree(self):
        """
        更新时间点树形视图
        """
        # 清空现有数据
        for item in self.time_points_tree.get_children():
            self.time_points_tree.delete(item)
        # 添加新数据
        for i, time_point in enumerate(self.time_points):
            self.time_points_tree.insert('', tk.END, iid=str(i), values=(
                time_point.time,
                time_point.action,
                time_point.signal_source,
                time_point.mute_type,
                time_point.volume
            ))
    
    def on_ok(self):
        """
        确定按钮点击事件
        """
        # 获取输入值
        name = self.name_var.get().strip()
        priority = self.priority_var.get()
        enabled = self.enable_var.get()
        
        # 验证输入
        if not name:
            messagebox.showerror("错误", "请输入任务名称")
            return
        
        if not self.time_points:
            messagebox.showerror("错误", "请至少添加一个时间点")
            return
        
        # 从勾选框获取执行天数
        days_list = []
        for i, var in enumerate(self.days_vars):
            if var.get():
                days_list.append(i)
        
        # 验证至少选择了一天
        if not days_list:
            messagebox.showerror("错误", "请至少选择一天执行任务")
            return
        
        # 设置结果
        self.result = {
            "name": name,
            "time_points": self.time_points,
            "days": days_list,
            "enabled": enabled,
            "priority": priority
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


class TimePointDialog(tk.Toplevel):
    """时间点编辑对话框"""
    def __init__(self, parent, time_point=None):
        """
        初始化时间点编辑对话框
        参数:
            parent: 父窗口
            time_point: 要编辑的TaskTimePoint对象，None表示新建
        """
        super().__init__(parent)
        self.parent = parent
        self.time_point = time_point
        self.title("编辑时间点" if time_point else "添加时间点")
        self.geometry("400x300")
        self.resizable(False, False)
        self.result = None
        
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
        dialog_width = 400
        dialog_height = 300
        x = parent_x + (parent_width - dialog_width) // 2
        y = parent_y + (parent_height - dialog_height) // 2
        
        # 设置位置
        self.geometry(f"{dialog_width}x{dialog_height}+{x}+{y}")
    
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
        
        # 操作类型
        action_frame = ttk.Frame(main_frame)
        action_frame.pack(fill=tk.X, pady=5)
        ttk.Label(action_frame, text="操作类型:", width=10).pack(side=tk.LEFT)
        self.action_var = tk.StringVar(value=self.time_point.action if self.time_point else "开机")
        actions = ["开机", "关机", "切换信号源", "设置静音", "调整音量"]
        ttk.Combobox(action_frame, textvariable=self.action_var, values=actions, width=28).pack(side=tk.LEFT, fill=tk.X, expand=True)
        
        # 信号源
        source_frame = ttk.Frame(main_frame)
        source_frame.pack(fill=tk.X, pady=5)
        ttk.Label(source_frame, text="信号源:", width=10).pack(side=tk.LEFT)
        self.source_var = tk.StringVar(value=getattr(self.time_point, 'signal_source', 'HDMI'))
        sources = ["HDMI", "VGA", "DP", "DVI", "网络"]
        ttk.Combobox(source_frame, textvariable=self.source_var, values=sources, width=28).pack(side=tk.LEFT, fill=tk.X, expand=True)
        
        # 静音类型
        mute_frame = ttk.Frame(main_frame)
        mute_frame.pack(fill=tk.X, pady=5)
        ttk.Label(mute_frame, text="静音类型:", width=10).pack(side=tk.LEFT)
        self.mute_var = tk.StringVar(value=getattr(self.time_point, 'mute_type', '全静音'))
        mute_types = ["全静音", "仅视频", "仅音频", "取消静音"]
        ttk.Combobox(mute_frame, textvariable=self.mute_var, values=mute_types, width=28).pack(side=tk.LEFT, fill=tk.X, expand=True)
        
        # 音量
        volume_frame = ttk.Frame(main_frame)
        volume_frame.pack(fill=tk.X, pady=5)
        ttk.Label(volume_frame, text="音量:", width=10).pack(side=tk.LEFT)
        self.volume_var = tk.IntVar(value=getattr(self.time_point, 'volume', 50))
        ttk.Scale(volume_frame, from_=0, to=100, variable=self.volume_var, orient=tk.HORIZONTAL).pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.volume_label = ttk.Label(volume_frame, text=str(getattr(self.time_point, 'volume', 50)), width=5)
        self.volume_label.pack(side=tk.LEFT, padx=5)
        # 绑定音量变化事件
        self.volume_var.trace_add("write", self.update_volume_label)
        
        # 执行时间
        time_frame = ttk.Frame(main_frame)
        time_frame.pack(fill=tk.X, pady=5)
        ttk.Label(time_frame, text="执行时间:", width=10).pack(side=tk.LEFT)
        # 小时选择
        self.hour_var = tk.IntVar(value=int(self.time_point.time.split(":")[0]) if self.time_point and hasattr(self.time_point, 'time') and ':' in getattr(self.time_point, 'time', '') else 0)
        ttk.Combobox(time_frame, textvariable=self.hour_var, values=[str(i).zfill(2) for i in range(24)], width=5).pack(side=tk.LEFT, padx=5)
        ttk.Label(time_frame, text=":").pack(side=tk.LEFT)
        # 分钟选择
        self.minute_var = tk.IntVar(value=int(self.time_point.time.split(":")[1]) if self.time_point and hasattr(self.time_point, 'time') and ':' in getattr(self.time_point, 'time', '') else 0)
        ttk.Combobox(time_frame, textvariable=self.minute_var, values=[str(i).zfill(2) for i in range(60)], width=5).pack(side=tk.LEFT, padx=5)
    
    def update_volume_label(self, *args):
        """
        更新音量标签
        """
        self.volume_label.config(text=str(self.volume_var.get()))
    
    def on_ok(self):
        """
        确定按钮点击事件
        """
        # 获取输入值
        action = self.action_var.get()
        signal_source = self.source_var.get()
        mute_type = self.mute_var.get()
        volume = self.volume_var.get()
        hour = self.hour_var.get()
        minute = self.minute_var.get()
        
        # 构建时间字符串
        time_str = f"{hour}:{minute}"
        
        # 设置结果
        self.result = {
            "action": action,
            "signal_source": signal_source,
            "mute_type": mute_type,
            "volume": volume,
            "time": time_str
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


class AddTaskDialog(BaseTaskDialog):
    """添加任务对话框"""
    def __init__(self, parent):
        """
        初始化添加任务对话框
        参数:
            parent: 父窗口
        """
        super().__init__(parent, "添加任务")


class EditTaskDialog(BaseTaskDialog):
    """编辑任务对话框"""
    def __init__(self, parent, task):
        """
        初始化编辑任务对话框
        参数:
            parent: 父窗口
            task: 要编辑的ScheduledTask对象
        """
        super().__init__(parent, "编辑任务")
        self.task = task
        self.time_points = list(task.time_points)
        
        # 设置初始值
        self.name_var.set(task.name)
        for i, var in enumerate(self.days_vars):
            var.set(i in task.days)
        self.priority_var.set(task.priority)
        self.priority_label.config(text=str(task.priority))
        self.enable_var.set(task.enabled)
        
        # 初始化时间点树形视图
        self.update_time_points_tree()