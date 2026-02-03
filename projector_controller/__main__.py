import tkinter as tk
import traceback
from .ui.main_window import ProjectorController
from .utils.logger import logger


def main():
    """
    主入口函数
    """
    try:
        logger.info("开始创建根窗口...")
        # 创建根窗口
        root = tk.Tk()
        logger.info("根窗口创建成功")
        
        logger.info("开始创建控制器实例...")
        # 创建控制器实例
        app = ProjectorController(root)
        logger.info("控制器实例创建成功")
        
        logger.info("开始运行主循环...")
        # 运行主循环
        root.mainloop()
        logger.info("主循环结束")
    except Exception as e:
        error_msg = f"程序运行失败: {e}"
        logger.error(error_msg)
        logger.error(traceback.format_exc())
        print(f"错误: {error_msg}")
        print("详细错误信息:")
        print(traceback.format_exc())
        input("按回车键退出...")


if __name__ == "__main__":
    try:
        logger.info("程序启动")
        main()
        logger.info("程序正常退出")
    except Exception as e:
        error_msg = f"程序启动失败: {e}"
        logger.error(error_msg)
        logger.error(traceback.format_exc())
        print(f"错误: {error_msg}")
        print("详细错误信息:")
        print(traceback.format_exc())
        input("按回车键退出...")
