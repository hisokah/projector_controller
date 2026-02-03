import sys
import os

def resource_path(relative_path: str) -> str:
    """获取资源文件的绝对路径（兼容打包前后两种运行环境）"""
    try:
        # PyInstaller 打包后，资源文件位于临时目录 _MEIPASS 中
        base_path = sys._MEIPASS
    except Exception:
        # 未打包开发环境时，使用当前工作目录作为基准路径
        base_path = os.path.abspath(".")
    
    # 特殊处理逻辑：resources 目录在打包后位于临时目录根部
    if relative_path.startswith("resources/"):
        return os.path.join(base_path, relative_path)
    
    return os.path.join(base_path, relative_path)

# 使用示例（在需要加载资源的地方必须按此方式替换路径）：
# icon_path = resource_path("resources/icon.ico")
# config_path = resource_path("resources/default_config.json")
