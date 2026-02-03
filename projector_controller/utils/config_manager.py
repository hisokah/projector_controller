import json
import os
from pathlib import Path
from typing import Dict, Any, Optional

from .error_handler import ErrorHandler
from .resource_utils import resource_path


class ConfigManager:
    """配置管理器，负责配置文件的读写操作"""
    def __init__(self, config_file: str):
        """
        初始化配置管理器
        参数:
            config_file (str): 配置文件路径
        """
        self.config_file = config_file
        self.config = {}
        self.load_config()

    def load_config(self):
        """
        加载配置文件
        """
        try:
            if os.path.exists(self.config_file):
                with open(self.config_file, "r", encoding="utf-8") as f:
                    self.config = json.load(f)
                print(f"加载配置文件成功: {self.config_file}")
            else:
                print(f"配置文件不存在，使用默认配置: {self.config_file}")
                # 加载默认配置
                from .config_manager import get_default_config
                self.config = get_default_config()
                # 保存默认配置到文件
                self.save_config()
        except Exception as e:
            ErrorHandler.handle_error(e, error_type=ErrorHandler.ErrorType.CONFIG,
                                   severity=ErrorHandler.ErrorSeverity.ERROR,
                                   show_message=False)
            # 出错时使用默认配置
            from .config_manager import get_default_config
            self.config = get_default_config()

    def save_config(self):
        """
        保存配置文件
        """
        try:
            # 确保目录存在
            config_dir = os.path.dirname(self.config_file)
            if config_dir:
                os.makedirs(config_dir, exist_ok=True)
            
            with open(self.config_file, "w", encoding="utf-8") as f:
                json.dump(self.config, f, ensure_ascii=False, indent=2)
            print(f"保存配置文件成功: {self.config_file}")
        except Exception as e:
            ErrorHandler.handle_error(e, error_type=ErrorHandler.ErrorType.CONFIG,
                                   severity=ErrorHandler.ErrorSeverity.ERROR,
                                   show_message=False)

    def get(self, key: str, default: Any = None) -> Any:
        """
        获取配置值
        参数:
            key (str): 配置键
            default (Any): 默认值
        返回:
            Any: 配置值
        """
        return self.config.get(key, default)

    def set(self, key: str, value: Any):
        """
        设置配置值
        参数:
            key (str): 配置键
            value (Any): 配置值
        """
        self.config[key] = value
        self.save_config()

    def update(self, config_dict: Dict[str, Any]):
        """
        更新配置
        参数:
            config_dict (Dict[str, Any]): 配置字典
        """
        self.config.update(config_dict)
        self.save_config()

    def clear(self):
        """
        清空配置
        """
        self.config.clear()
        self.save_config()

    def get_all(self) -> Dict[str, Any]:
        """
        获取所有配置
        返回:
            Dict[str, Any]: 配置字典
        """
        return self.config


# 全局配置管理器实例
_config_manager = None


def get_config_dir() -> Path:
    """
    获取配置文件目录
    返回:
        Path: 配置文件目录路径
    """
    import sys
    import os
    
    # 确定程序根目录
    if getattr(sys, 'frozen', False):
        # 打包后的环境
        config_dir = Path(sys.executable).parent
    else:
        # 开发环境
        # 尝试多种方式确定程序根目录
        # 方式1：使用当前工作目录
        cwd = Path.cwd()
        # 方式2：使用脚本所在目录
        script_dir = Path(__file__).parent.parent.parent
        
        # 检查哪个目录包含run.py文件，确定为程序根目录
        if (cwd / "run.py").exists():
            config_dir = cwd
        elif (script_dir / "run.py").exists():
            config_dir = script_dir
        else:
            # 如果都找不到，使用当前工作目录
            config_dir = cwd
    
    # 创建目录（如果不存在）
    config_dir.mkdir(parents=True, exist_ok=True)
    return config_dir


def get_default_config() -> Dict[str, Any]:
    """
    获取默认配置
    返回:
        Dict[str, Any]: 默认配置字典
    """
    return {
        "log_max_lines": 1000,
        "log_level": "INFO",
        "timeout": 5,
        "retry_count": 3,
        "scan_threads": 20,
        "check_interval": 60,
        "notify_enable": True,
        "thresholds": {
            "consecutive_errors": 3,
            "response_time": 3.0,
            "lamp_hours": 2000,
            "filter_hours": 500
        },
        "security": {
            "password_encrypted": False  # 迁移状态标记
        }
    }


def load_config() -> Dict[str, Any]:
    """
    加载配置
    返回:
        Dict[str, Any]: 配置字典
    """
    global _config_manager
    config_dir = get_config_dir()
    config_file = str(config_dir / "config.json")
    
    if _config_manager is None:
        _config_manager = ConfigManager(config_file)
    
    return _config_manager.get_all()


def save_config(config: Dict[str, Any]):
    """
    保存配置
    参数:
        config: 配置字典
    """
    global _config_manager
    config_dir = get_config_dir()
    config_file = str(config_dir / "config.json")
    
    if _config_manager is None:
        _config_manager = ConfigManager(config_file)
    
    _config_manager.update(config)


def save_thresholds(thresholds: Dict[str, Any]):
    """
    保存阈值配置
    参数:
        thresholds: 阈值配置字典
    """
    config = load_config()
    config["thresholds"].update(thresholds)
    save_config(config)
