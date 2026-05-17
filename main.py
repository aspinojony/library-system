from view.login_window import LoginWindow
from PyQt5.QtWidgets import QApplication
import logging
import os
import sys

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from util.scheduler_service import start_scheduler, shutdown_scheduler

'''
快速开始（推荐 Docker 部署）：
    docker compose up -d              # 启动 MySQL + Redis
    cp .env.example .env              # 配置连接参数（默认值通常够用）
    python generate_data.py           # 提示时输入 1，建库 + 写入示例数据
    python main.py                    # 启动主程序
'''

if __name__ == '__main__':
    log_level = os.environ.get('LOG_LEVEL', 'INFO').upper()
    logging.basicConfig(level=getattr(logging, log_level, logging.INFO),
                        format='%(asctime)s [%(levelname)s] %(name)s: %(message)s')
    app = QApplication(sys.argv)

    start_scheduler()
    app.aboutToQuit.connect(shutdown_scheduler)

    win = LoginWindow()
    win.show()
    sys.exit(app.exec_())
