import asyncio
import json
import os
import threading
import time
import traceback
from datetime import datetime
from typing import Dict, List, Optional, Any, Callable

import pytz

from .pjlink_protocol import PJLinkClient, SignalSourceManager, MUTE_TYPE_MAP
from .device_manager import Projector
from ..utils.logger import logger
from ..utils.error_handler import ErrorHandler
from ..utils.config_manager import get_config_dir

# 获取配置目录
CONFIG_DIR = get_config_dir()
TASK_FILE = str(CONFIG_DIR / "tasks.json")
TIMEZONE = pytz.timezone("Asia/Shanghai")


class TaskTimePoint:
    """任务时间点类，定义单个时间点的操作"""
    def __init__(self, time_str: str, action: str, signal_source: str = "HDMI", mute_type: str = "全静音", volume: int = 50):
        """
        初始化任务时间点
        参数:
            time_str (str): 执行时间 (HH:MM)
            action (str): 操作类型
            signal_source (str): 信号源
            mute_type (str): 静音类型
            volume (int): 音量值
        """
        self.time: str = time_str  # HH:MM
        self.action: str = action  # 开机 / 关机 / 切换信号源 / 等
        self.signal_source: str = signal_source  # 信号源类型
        self.mute_type: str = mute_type  # 静音类型
        self.volume: int = volume  # 音量值

    def to_dict(self) -> Dict[str, Any]:
        """
        将时间点转换为字典
        返回:
            Dict[str, Any]: 时间点信息字典
        """
        return {
            "time": self.time,
            "action": self.action,
            "signal_source": self.signal_source,
            "mute_type": self.mute_type,
            "volume": self.volume,
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> 'TaskTimePoint':
        """
        从字典创建时间点
        参数:
            d (Dict[str, Any]): 时间点信息字典
        返回:
            TaskTimePoint: 时间点对象
        """
        return cls(
            d["time"],
            d["action"],
            d.get("signal_source", "HDMI"),
            d.get("mute_type", "全静音"),
            d.get("volume", 50),
        )


class ScheduledTask:
    """定时任务类"""
    def __init__(self, name: str, time_points: List[TaskTimePoint], days: List[int], enabled: bool = True, priority: int = 5):
        """
        初始化定时任务
        参数:
            name (str): 任务名称
            time_points (List[TaskTimePoint]): 任务时间点列表
            days (List[int]): 执行天数 [0,1,2…] 0=周一
            enabled (bool): 是否启用
            priority (int): 任务优先级，1-10，10最高
        """
        self.name: str = name
        self.time_points: List[TaskTimePoint] = time_points
        # 确保days是列表类型
        if isinstance(days, list):
            self.days: List[int] = days      # [0,1,2…] 0=周一
        else:
            # 如果不是列表，转换为默认值
            self.days: List[int] = list(range(7))
        self.enabled: bool = enabled
        self.priority: int = priority  # 任务优先级，1-10，10最高
        self.last_executed: Optional[Dict[str, str]] = {}  # 每个时间点的最后执行日期
        # 初始化每个时间点的最后执行日期
        for time_point in self.time_points:
            self.last_executed[time_point.time] = None

    def to_dict(self) -> Dict[str, Any]:
        """
        将任务转换为字典
        返回:
            Dict[str, Any]: 任务信息字典
        """
        return {
            "name": self.name,
            "time_points": [tp.to_dict() for tp in self.time_points],
            "days": self.days,
            "enabled": self.enabled,
            "priority": self.priority,
            "last_executed": self.last_executed,
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> 'ScheduledTask':
        """
        从字典创建任务
        参数:
            d (Dict[str, Any]): 任务信息字典
        返回:
            ScheduledTask: 任务对象
        """
        # 处理旧格式的任务数据
        if "time" in d and "action" in d:
            # 旧格式，转换为新格式
            time_point = TaskTimePoint(
                d["time"],
                d["action"],
                d.get("signal_source", "HDMI"),
                d.get("mute_type", "全静音"),
                d.get("volume", 50),
            )
            time_points = [time_point]
        else:
            # 新格式，直接使用time_points
            time_points = [TaskTimePoint.from_dict(tp) for tp in d.get("time_points", [])]
        
        task = cls(
            d["name"],
            time_points,
            d.get("days", list(range(7))),
            d.get("enabled", True),
            d.get("priority", 5),
        )
        task.last_executed = d.get("last_executed", {})
        return task


class TaskActionManager:
    """任务操作管理类，专门处理不同类型的操作"""
    @staticmethod
    def _handle_error(e: Exception, error_type: str, severity: str) -> None:
        """
        统一处理错误
        参数:
            e (Exception): 错误对象
            error_type (str): 错误类型
            severity (str): 错误严重程度
        """
        ErrorHandler.handle_error(e, error_type=error_type,
                               severity=severity,
                               show_message=False)

    @staticmethod
    async def execute_action(action_type: str, proj: Projector, **kwargs) -> bool:
        """
        执行指定类型的操作
        参数:
            action_type (str): 操作类型
            proj (Projector): 投影机对象
            **kwargs: 操作相关的参数
        返回:
            bool: 操作是否成功
        """
        try:
            if action_type == "开机":
                await PJLinkClient.power_on(proj.ip, proj.password)
            elif action_type == "关机":
                await PJLinkClient.power_off(proj.ip, proj.password)
            elif action_type == "切换信号源":
                signal_source = kwargs.get("signal_source", "HDMI")
                source_code = SignalSourceManager.get_source_code(signal_source)
                await PJLinkClient.set_input_source(proj.ip, proj.password, source_code)
            elif action_type == "设置静音":
                mute_type = kwargs.get("mute_type", "全静音")
                mute_code = MUTE_TYPE_MAP.get(mute_type, "31")  # 默认全静音
                # 构建静音命令
                if mute_code == "31":  # 全静音
                    await PJLinkClient.set_mute(proj.ip, proj.password, True, True)
                elif mute_code == "11":  # 视频静音
                    await PJLinkClient.set_mute(proj.ip, proj.password, True, False)
                elif mute_code == "21":  # 音频静音
                    await PJLinkClient.set_mute(proj.ip, proj.password, False, True)
                elif mute_code == "30":  # 取消静音
                    await PJLinkClient.set_mute(proj.ip, proj.password, False, False)
            elif action_type == "画面冻结":
                # 画面冻结命令 (使用标准PJLink FREZ命令)
                await PJLinkClient.set_freeze(proj.ip, proj.password, True)
            elif action_type == "画面恢复":
                # 画面恢复命令 (使用标准PJLink FREZ命令)
                await PJLinkClient.set_freeze(proj.ip, proj.password, False)
            elif action_type == "调整音量":
                volume = kwargs.get("volume", 50)
                # 音量命令 (使用标准PJLink SVOL命令)
                await PJLinkClient.set_volume(proj.ip, proj.password, volume)
            elif action_type == "增加麦克风音量":
                # 麦克风音量增加命令 (使用标准PJLink MVOL命令)
                await PJLinkClient.set_microphone_volume(proj.ip, proj.password, True)
            elif action_type == "减少麦克风音量":
                # 麦克风音量减少命令 (使用标准PJLink MVOL命令)
                await PJLinkClient.set_microphone_volume(proj.ip, proj.password, False)
            return True
        except Exception as e:
            TaskActionManager._handle_error(e, ErrorHandler.ErrorType.PROTOCOL, ErrorHandler.ErrorSeverity.ERROR)
            return False

    @staticmethod
    async def execute_actions_batch(action_type: str, projectors: List[Projector], **kwargs) -> List[Dict[str, Any]]:
        """
        批量执行操作，使用间隔发送命令，防止命令堵塞
        参数:
            action_type (str): 操作类型
            projectors (List[Projector]): 投影机对象列表
            **kwargs: 操作相关的参数
        返回:
            List[Dict[str, Any]]: 每个投影机的执行结果
        """
        # 执行结果列表
        execution_results = []
        # 命令发送间隔（秒）
        from ..utils.config_manager import load_config
        config = load_config()
        command_interval = config.get("command_interval", 0.1)
        
        # 逐个执行任务，添加间隔
        for i, proj in enumerate(projectors):
            # 添加间隔，避免同时发送过多命令
            if i > 0:
                await asyncio.sleep(command_interval)
            
            try:
                # 执行操作
                result = await TaskActionManager.execute_action(action_type, proj, **kwargs)
                # 验证操作结果（对于电源控制操作）
                if action_type in ["开机", "关机"]:
                    # 等待设备响应（开机/关机需要一定时间）
                    await asyncio.sleep(1)
                    # 验证操作是否成功
                    is_success = await TaskActionManager.verify_power_action(action_type, proj)
                    result_info = {
                        "ip": proj.ip,
                        "name": proj.name,
                        "status": "成功" if is_success else "失败",
                        "error": "" if is_success else "验证操作结果失败"
                    }
                else:
                    # 其他操作直接使用执行结果
                    result_info = {
                        "ip": proj.ip,
                        "name": proj.name,
                        "status": "成功" if result else "失败",
                        "error": ""
                    }
            except Exception as e:
                # 执行失败，添加错误信息
                result_info = {
                    "ip": proj.ip,
                    "name": proj.name,
                    "status": "失败",
                    "error": str(e)
                }
            
            execution_results.append(result_info)
        
        return execution_results
    
    @staticmethod
    async def verify_power_action(action_type: str, proj: Projector) -> bool:
        """
        验证电源控制操作结果
        参数:
            action_type (str): 操作类型（开机/关机）
            proj (Projector): 投影机对象
        返回:
            bool: 操作是否成功
        """
        try:
            from .pjlink_protocol import PJLinkClient
            # 查询电源状态
            power_status = await PJLinkClient.get_power_status(proj.ip, proj.password)
            
            # 验证状态是否符合预期
            if action_type == "开机":
                # 开机操作后，状态应该是"开机"或"预热"
                return power_status in ["开机", "预热"]
            elif action_type == "关机":
                # 关机操作后，状态应该是"关机"或"冷却"
                return power_status in ["关机", "冷却"]
            return False
        except Exception:
            # 验证失败，但不影响主操作结果
            return False


class ProjectorTaskAssociation:
    """投影机与任务关联类"""
    def __init__(self):
        """
        初始化投影机与任务关联
        """
        self.associations: Dict[str, List[str]] = {}  # {projector_ip: [task_name1, task_name2, ...]}
        self.association_file = str(CONFIG_DIR / "projector_task_associations.json")
        self.load_associations()

    def load_associations(self):
        """
        加载投影机与任务的关联
        """
        if os.path.exists(self.association_file):
            try:
                with open(self.association_file, "r", encoding="utf-8") as f:
                    self.associations = json.load(f)
            except Exception as e:
                logger.error(f"加载投影机任务关联失败: {e}")

    def save_associations(self):
        """
        保存投影机与任务的关联
        """
        try:
            with open(self.association_file, "w", encoding="utf-8") as f:
                json.dump(self.associations, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"保存投影机任务关联失败: {e}")

    def associate_task(self, projector_ip: str, task_name: str):
        """
        将任务关联到投影机
        参数:
            projector_ip (str): 投影机IP
            task_name (str): 任务名称
        """
        if projector_ip not in self.associations:
            self.associations[projector_ip] = []
        if task_name not in self.associations[projector_ip]:
            self.associations[projector_ip].append(task_name)
            self.save_associations()

    def dissociate_task(self, projector_ip: str, task_name: str):
        """
        解除投影机与任务的关联
        参数:
            projector_ip (str): 投影机IP
            task_name (str): 任务名称
        """
        if projector_ip in self.associations:
            if task_name in self.associations[projector_ip]:
                self.associations[projector_ip].remove(task_name)
                self.save_associations()

    def get_tasks_for_projector(self, projector_ip: str) -> List[str]:
        """
        获取投影机关联的任务列表
        参数:
            projector_ip (str): 投影机IP
        返回:
            List[str]: 任务名称列表
        """
        return self.associations.get(projector_ip, [])

    def get_projectors_for_task(self, task_name: str) -> List[str]:
        """
        获取关联了指定任务的投影机列表
        参数:
            task_name (str): 任务名称
        返回:
            List[str]: 投影机IP列表
        """
        projectors = []
        for projector_ip, tasks in self.associations.items():
            if task_name in tasks:
                projectors.append(projector_ip)
        return projectors


class Scheduler(threading.Thread):
    """调度器，负责定时任务的管理和执行"""
    def __init__(self, projectors: List[Projector], logger_func: Callable[[str], None]):
        """
        初始化调度器
        参数:
            projectors (List[Projector]): 投影机列表
            logger_func (Callable[[str], None]): 日志记录函数
        """
        super().__init__(daemon=True)
        self.projectors = projectors
        self.logger = logger_func
        self.tasks = []
        self.task_history = []  # 记录任务执行历史
        self.running = True
        self.projector_task_association = ProjectorTaskAssociation()
        self.load_tasks()

    def load_tasks(self):
        """加载任务"""
        # 检查旧位置是否存在配置文件
        old_task_file = "tasks.json"
        if os.path.exists(old_task_file) and not os.path.exists(TASK_FILE):
            # 读取旧配置并迁移
            try:
                with open(old_task_file, "r", encoding="utf-8") as f:
                    old_config = json.load(f)
                # 写入新位置
                with open(TASK_FILE, "w", encoding="utf-8") as f:
                    json.dump(old_config, f, ensure_ascii=False, indent=2)
                self.tasks = [ScheduledTask.from_dict(d) for d in old_config]
                if hasattr(self, 'logger'):
                    self.logger(f"已迁移任务配置文件从 {old_task_file} 到 {TASK_FILE}")
                return
            except Exception as e:
                if hasattr(self, 'logger'):
                    self.logger(f"迁移任务配置文件失败: {e}")
        # 正常加载配置
        if os.path.exists(TASK_FILE):
            with open(TASK_FILE, "r", encoding="utf-8") as f:
                self.tasks = [ScheduledTask.from_dict(d) for d in json.load(f)]

    def save_tasks(self):
        """保存任务"""
        with open(TASK_FILE, "w", encoding="utf-8") as f:
            json.dump([t.to_dict() for t in self.tasks], f, ensure_ascii=False, indent=2)

    def run(self):
        """调度器主循环"""
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        last_check_time = None
        last_check_minute = -1
        loop_count = 0
        max_loop_frequency = 10  # 最大每秒循环次数
        while self.running:
            try:
                # 限制循环频率，防止CPU过度消耗
                start_time = time.monotonic()
                now = datetime.now(TIMEZONE)
                today_str = now.strftime("%Y-%m-%d")
                current_time = now.strftime("%H:%M")
                current_day = now.weekday()
                current_minute = now.minute
                # 使用时间差和分钟比较的双重检查，避免忙等待
                if last_check_time:
                    time_diff = (now - last_check_time).total_seconds()
                    # 确保至少等待30秒，或分钟数发生变化
                    if time_diff < 30 and current_minute == last_check_minute:
                        # 动态调整睡眠时间，防止忙等待
                        sleep_time = max(1, 30 - int(time_diff))
                        time.sleep(sleep_time)
                        continue
                last_check_time = now
                last_check_minute = current_minute
                for task in self.tasks:
                    if not task.enabled:
                        continue
                    if current_day in task.days:
                        # 检查每个时间点
                        for time_point in task.time_points:
                            # 今天该时间点已执行过则跳过
                            if task.last_executed.get(time_point.time) == today_str:
                                continue
                            if current_time == time_point.time:
                                self.logger(f"定时任务触发: {task.name} {time_point.action} {time_point.time}")
                                loop.run_until_complete(self.execute_task(task, time_point))
                                task.last_executed[time_point.time] = today_str
                                self.save_tasks()
                # 确保循环频率不超过限制
                elapsed_time = time.monotonic() - start_time
                if elapsed_time < 1 / max_loop_frequency:
                    time.sleep((1 / max_loop_frequency) - elapsed_time)
                # 移除固定的10秒等待，仅保留动态计算的sleep逻辑
            except Exception as e:
                self.logger(f"调度器异常: {e}")
                self.logger(f"错误详情:\n{traceback.format_exc()}")
                # 异常情况下睡眠更长时间
                time.sleep(30)

    async def execute_task(self, task, time_point):
        """
        执行任务
        参数:
            task (ScheduledTask): 任务对象
            time_point (TaskTimePoint): 任务时间点对象
        """
        projector_results = []
        success_count = 0
        failure_count = 0
        # 定义单个投影机任务执行函数
        async def execute_single_projector_task(proj):
            proj_result = {
                "ip": proj.ip,
                "name": proj.name,
                "status": "成功",
                "error": ""
            }
            retry_count = 0
            max_retries = 2
            while retry_count <= max_retries:
                try:
                    # 使用TaskActionManager执行不同类型的操作
                    success = await TaskActionManager.execute_action(
                        time_point.action,
                        proj,
                        signal_source=time_point.signal_source,
                        mute_type=time_point.mute_type,
                        volume=time_point.volume
                    )
                    if success:
                        self.logger(f"执行成功: {proj.name} {time_point.action} {time_point.time}")
                        await asyncio.sleep(1)
                        return proj_result, True
                    else:
                        raise Exception("操作执行失败")
                except Exception as e:
                    # 分析错误类型
                    error_msg = str(e)
                    error_type = ErrorHandler._determine_error_type(e)
                    # 检查是否为不可恢复的操作错误
                    is_unrecoverable_error = (
                        "无效信号源" in error_msg or
                        "参数错误" in error_msg or
                        "未定义命令" in error_msg or
                        "设备故障" in error_msg or
                        error_type != ErrorHandler.ErrorType.NETWORK
                    )
                    if is_unrecoverable_error:
                        # 不可恢复的错误，直接返回错误信息
                        proj_result["status"] = "失败"
                        proj_result["error"] = error_msg
                        self.logger(f"执行失败（不可恢复）: {proj.name} {e}")
                        return proj_result, False
                    elif retry_count >= max_retries:
                        # 可恢复的错误，但已达到最大重试次数
                        proj_result["status"] = "失败"
                        proj_result["error"] = f"网络错误，已重试{max_retries}次: {error_msg}"
                        self.logger(f"执行失败（重试{max_retries}次）: {proj.name} {e}")
                        self.logger(f"错误详情:\n{traceback.format_exc()}")
                        return proj_result, False
                    else:
                        # 可恢复的错误，进行重试
                        retry_count += 1
                        # 重试前短暂等待
                        await asyncio.sleep(2)
                        self.logger(f"执行失败（网络错误），正在重试 ({retry_count}/{max_retries}): {proj.name} {e}")
            return proj_result, False
        try:
            # 获取关联了该任务的投影机
            associated_projector_ips = self.projector_task_association.get_projectors_for_task(task.name)
            # 如果没有关联的投影机，使用所有投影机
            projectors_to_execute = []
            if associated_projector_ips:
                # 只执行关联了该任务的投影机
                for proj in self.projectors:
                    if proj.ip in associated_projector_ips:
                        projectors_to_execute.append(proj)
            else:
                # 没有关联的投影机，使用所有投影机
                projectors_to_execute = self.projectors
            # 创建所有投影机的任务
            tasks = []
            for proj in projectors_to_execute:
                tasks.append(execute_single_projector_task(proj))
            # 并行执行所有任务
            results = await asyncio.gather(*tasks, return_exceptions=True)
            # 处理执行结果
            for result in results:
                if isinstance(result, Exception):
                    # 任务执行过程中出现异常
                    error_msg = str(result)
                    proj_result = {
                        "ip": "未知",
                        "name": "未知",
                        "status": "失败",
                        "error": error_msg
                    }
                    projector_results.append(proj_result)
                    failure_count += 1
                    self.logger(f"任务执行异常: {error_msg}")
                else:
                    proj_result, success = result
                    projector_results.append(proj_result)
                    if success:
                        success_count += 1
                    else:
                        failure_count += 1
        finally:
            # 确定任务整体状态
            if failure_count == 0:
                overall_status = "成功"
            elif success_count == 0:
                overall_status = "失败"
            else:
                overall_status = "部分成功"
            # 记录任务执行历史
            self.task_history.append({
                "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "task": task.name,
                "action": time_point.action,
                "time_point": time_point.time,
                "status": overall_status,
                "success_count": success_count,
                "failure_count": failure_count,
                "total_count": len(projector_results),
                "projectors": projector_results
            })
            # 限制历史记录数量，最多保留100条
            if len(self.task_history) > 100:
                self.task_history = self.task_history[-100:]

    def _find_task(self, task_name: str) -> Optional[ScheduledTask]:
        """
        查找任务
        参数:
            task_name (str): 任务名称
        返回:
            Optional[ScheduledTask]: 任务对象或None
        """
        for task in self.tasks:
            if task.name == task_name:
                return task
        return None

    def _find_task_index(self, task_name: str) -> Optional[int]:
        """
        查找任务索引
        参数:
            task_name (str): 任务名称
        返回:
            Optional[int]: 任务索引或None
        """
        for i, task in enumerate(self.tasks):
            if task.name == task_name:
                return i
        return None

    def add_task(self, task: ScheduledTask):
        """
        添加任务
        参数:
            task (ScheduledTask): 任务对象
        """
        self.tasks.append(task)
        self.save_tasks()
        self.logger(f"添加任务: {task.name}")

    def update_task(self, task: ScheduledTask):
        """
        更新任务
        参数:
            task (ScheduledTask): 任务对象
        """
        index = self._find_task_index(task.name)
        if index is not None:
            self.tasks[index] = task
            self.save_tasks()
            self.logger(f"更新任务: {task.name}")

    def delete_task(self, task_name: str):
        """
        删除任务
        参数:
            task_name (str): 任务名称
        """
        # 过滤掉要删除的任务
        self.tasks = [t for t in self.tasks if t.name != task_name]
        self.save_tasks()
        # 同时从所有投影机的关联中移除该任务
        for projector_ip in list(self.projector_task_association.associations.keys()):
            self.projector_task_association.dissociate_task(projector_ip, task_name)
        self.logger(f"删除任务: {task_name}")

    def get_task(self, task_name: str) -> Optional[ScheduledTask]:
        """
        获取任务
        参数:
            task_name (str): 任务名称
        返回:
            Optional[ScheduledTask]: 任务对象
        """
        return self._find_task(task_name)

    def get_all_tasks(self) -> List[ScheduledTask]:
        """
        获取所有任务
        返回:
            List[ScheduledTask]: 任务列表
        """
        return self.tasks

    def get_task_history(self) -> List[Dict[str, Any]]:
        """
        获取任务执行历史
        返回:
            List[Dict[str, Any]]: 历史记录列表
        """
        return self.task_history

    def associate_projector_with_task(self, projector_ip: str, task_name: str):
        """
        将投影机与任务关联
        参数:
            projector_ip (str): 投影机IP
            task_name (str): 任务名称
        """
        self.projector_task_association.associate_task(projector_ip, task_name)
        self.logger(f"将投影机 {projector_ip} 与任务 {task_name} 关联")

    def dissociate_projector_from_task(self, projector_ip: str, task_name: str):
        """
        解除投影机与任务的关联
        参数:
            projector_ip (str): 投影机IP
            task_name (str): 任务名称
        """
        self.projector_task_association.dissociate_task(projector_ip, task_name)
        self.logger(f"解除投影机 {projector_ip} 与任务 {task_name} 的关联")

    def get_tasks_for_projector(self, projector_ip: str) -> List[ScheduledTask]:
        """
        获取投影机关联的任务列表
        参数:
            projector_ip (str): 投影机IP
        返回:
            List[ScheduledTask]: 任务列表
        """
        task_names = self.projector_task_association.get_tasks_for_projector(projector_ip)
        tasks = []
        for task_name in task_names:
            task = self.get_task(task_name)
            if task:
                tasks.append(task)
        # 按优先级排序，优先级高的在前
        tasks.sort(key=lambda t: t.priority, reverse=True)
        return tasks

    def get_projectors_for_task(self, task_name: str) -> List[Projector]:
        """
        获取关联了指定任务的投影机列表
        参数:
            task_name (str): 任务名称
        返回:
            List[Projector]: 投影机列表
        """
        projector_ips = self.projector_task_association.get_projectors_for_task(task_name)
        projectors = []
        for proj in self.projectors:
            if proj.ip in projector_ips:
                projectors.append(proj)
        return projectors
