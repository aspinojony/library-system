from view.login_window import LoginWindow
from PyQt5.QtWidgets import QApplication
import logging
import sys

from util.scheduler_service import start_scheduler, shutdown_scheduler

'''
- 确保本机启动了 MySQL 服务
- 如需 Redis 分布式锁，本机启动 Redis 服务（127.0.0.1:6379），不启动会自动降级到本地锁
- 修改 generate_data.py 中的密码并先运行一次
- 运行 main.py
'''

if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO,
                        format='%(asctime)s [%(levelname)s] %(name)s: %(message)s')
    app = QApplication(sys.argv)

    start_scheduler()
    app.aboutToQuit.connect(shutdown_scheduler)

    win = LoginWindow()
    win.show()
    sys.exit(app.exec_())
