import tkinter as tk
import tkinter.font as tkfont
import tkinter.ttk as ttk
from typing import Dict, Optional, Tuple


class FontManager:
    """字体管理器，负责统一程序内所有显示文字的字体样式"""
    
    # 默认字体配置
    DEFAULT_FONT_CONFIG = {
        "family": "Microsoft YaHei",  # 优先使用微软雅黑，适合中文显示
        "fallback": ["SimHei", "Arial", "Helvetica"],  # 回退字体
        "sizes": {
            "title": 9,          # 标题字体大小
            "subtitle": 9,       # 副标题字体大小
            "normal": 9,          # 正常文本字体大小
            "small": 8,           # 小文本字体大小
            "button": 9,          # 按钮文本字体大小
            "label": 9,           # 标签文本字体大小
            "entry": 8,           # 输入框文本字体大小
            "tree": 9,            # 树形控件文本字体大小
        }
    }
    
    def __init__(self):
        """初始化字体管理器"""
        self.font_config = self.DEFAULT_FONT_CONFIG
        # 延迟设置全局字体，直到有Tk根窗口创建后
        # self._setup_global_fonts()
    
    def _setup_global_fonts(self):
        """设置全局字体样式"""
        # 获取当前的默认字体
        default_font = tkfont.nametofont("TkDefaultFont")
        # 设置默认字体
        self._configure_font(default_font, "normal")
        
        # 设置其他标准字体
        self._setup_standard_fonts()
    
    def _setup_standard_fonts(self):
        """设置标准字体"""
        # 设置TkTextFont
        text_font = tkfont.nametofont("TkTextFont")
        self._configure_font(text_font, "normal")
        
        # 设置TkFixedFont
        fixed_font = tkfont.nametofont("TkFixedFont")
        fixed_font.configure(family="Consolas", size=self.font_config["sizes"]["normal"])
        
        # 设置TkMenuFont
        menu_font = tkfont.nametofont("TkMenuFont")
        self._configure_font(menu_font, "normal")
        
        # 设置TkHeadingFont
        heading_font = tkfont.nametofont("TkHeadingFont")
        self._configure_font(heading_font, "title")
    
    def _configure_font(self, font, font_type):
        """配置字体"""
        size = self.font_config["sizes"][font_type]
        # 尝试使用首选字体，如果不可用则使用回退字体
        for family in [self.font_config["family"]] + self.font_config["fallback"]:
            try:
                font.configure(family=family, size=size)
                break
            except Exception:
                continue
    
    def get_font(self, font_type: str = "normal") -> Tuple[str, int]:
        """
        获取字体配置
        参数:
            font_type: 字体类型
        返回:
            (字体家族, 字体大小) 元组
        """
        size = self.font_config["sizes"].get(font_type, self.font_config["sizes"]["normal"])
        return self.font_config["family"], size
    
    def get_font_tuple(self, font_type: str = "normal") -> Tuple[str, int, str]:
        """
        获取字体元组（包含样式）
        参数:
            font_type: 字体类型
        返回:
            (字体家族, 字体大小, 字体样式) 元组
        """
        family, size = self.get_font(font_type)
        return family, size, "normal"
    
    def configure_style(self, style_name: str, font_type: str = "normal"):
        """
        配置ttk样式的字体
        参数:
            style_name: 样式名称
            font_type: 字体类型
        """
        style = ttk.Style()
        family, size = self.get_font(font_type)
        style.configure(style_name, font=(family, size))
    
    def configure_all_styles(self):
        """配置所有ttk样式的字体"""
        style = ttk.Style()
        
        # 配置基本样式
        self.configure_style("TButton", "button")
        self.configure_style("TLabel", "label")
        self.configure_style("TEntry", "entry")
        self.configure_style("TCombobox", "entry")
        self.configure_style("TCheckbutton", "label")
        self.configure_style("TRadiobutton", "label")
        self.configure_style("TNotebook", "subtitle")
        self.configure_style("TNotebook.Tab", "subtitle")
        self.configure_style("TLabelframe", "subtitle")
        self.configure_style("TLabelframe.Label", "subtitle")
        self.configure_style("TTreeview", "tree")
        self.configure_style("TScrollbar", "small")
        self.configure_style("TProgressbar", "small")
    
    def get_scaled_font_size(self, base_size: int, dpi: int = 96) -> int:
        """
        根据DPI缩放字体大小
        参数:
            base_size: 基础字体大小
            dpi: 屏幕DPI
        返回:
            缩放后的字体大小
        """
        # 计算缩放比例
        scale_factor = dpi / 96
        # 缩放字体大小并取整
        scaled_size = int(round(base_size * scale_factor))
        # 确保字体大小在合理范围内
        return max(6, min(24, scaled_size))
    
    def update_for_dpi(self, root):
        """
        根据屏幕DPI更新字体设置
        参数:
            root: Tk根窗口
        """
        try:
            # 获取屏幕DPI
            dpi = root.winfo_fpixels("1i")
            # 更新字体大小
            for size_type, base_size in self.font_config["sizes"].items():
                self.font_config["sizes"][size_type] = self.get_scaled_font_size(base_size, dpi)
            # 重新设置全局字体
            self._setup_global_fonts()
            self.configure_all_styles()
        except Exception:
            # 如果获取DPI失败，使用默认设置
            pass


# 全局字体管理器实例
font_manager = None


def get_font_manager() -> FontManager:
    """
    获取字体管理器实例
    返回:
        FontManager: 字体管理器实例
    """
    global font_manager
    if font_manager is None:
        font_manager = FontManager()
    return font_manager
