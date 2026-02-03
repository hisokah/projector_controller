import logging
import os
from pathlib import Path

from .config_manager import get_config_dir

# 获取配置目录
CONFIG_DIR = get_config_dir()

# 配置logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(str(CONFIG_DIR / "projector_controller.log"), encoding='utf-8'),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)

# 默认日志最大行数
DEFAULT_LOG_MAX_LINES = 1000
# 日志配置文件
LOG_CONFIG_FILE = str(CONFIG_DIR / "log_config.json")


def load_log_config() -> int:
    """
    加载日志配置
    返回:
        int: 日志最大行数
    """
    try:
        if os.path.exists(LOG_CONFIG_FILE):
            import json
            with open(LOG_CONFIG_FILE, "r", encoding="utf-8") as f:
                config = json.load(f)
                return config.get("max_lines", DEFAULT_LOG_MAX_LINES)
    except Exception as e:
        logger.error(f"加载日志配置失败: {e}")
    return DEFAULT_LOG_MAX_LINES


def save_log_config(config: dict) -> None:
    """
    保存日志配置
    参数:
        config (dict): 日志配置字典，包含max_lines和log_level等
    """
    try:
        import json
        # 确保配置是字典类型
        if isinstance(config, dict):
            with open(LOG_CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(config, f, ensure_ascii=False, indent=2)
        else:
            # 如果不是字典，视为max_lines参数
            with open(LOG_CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump({"max_lines": config}, f, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.error(f"保存日志配置失败: {e}")


# 加载日志配置
LOG_MAX_LINES = load_log_config()
