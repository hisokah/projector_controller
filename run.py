#!/usr/bin/env python3
"""
启动脚本
"""

import traceback
from projector_controller.__main__ import main
from projector_controller.utils.logger import logger
from projector_controller.utils.resource_utils import resource_path

if __name__ == "__main__":
    try:
        logger.info("开始启动程序...")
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
