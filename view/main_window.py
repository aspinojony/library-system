"""
文件名：main_window.py
描述：主窗口。
"""
import sys
import traceback

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QIcon
from PyQt5.QtWidgets import QMainWindow, QMessageBox, QApplication, QListWidgetItem

from ui.main_window import Ui_MainWindow
from util.common_util import ROLE_MAP, APP_ICON, SYS_STYLE
from view.home_window import HomeWindow
from view.admin_dashboard import AdminDashboard
from view.book_manage_window import BookManageWindow
from view.borrow_info_window import BorrowInfoWindow
from view.about_window import AboutWindow
from view.message_info_window import MessageInfoWindow
from view.message_info_user_window import MessageInfoUserWindow
from view.seat_layout_window import SeatLayoutWindow
from view.reservation_window import ReservationWindow
from view.reading_room_window import ReadingRoomWindow
from view.credit_window import CreditWindow
from view.blacklist_window import BlacklistWindow


class MainWindow(Ui_MainWindow, QMainWindow):

    def __init__(self, login=None, username=None, role=None):
        super().__init__()
        self.setupUi(self)
        self.is_change_user = False
        self.username = username
        self.login_win = login
        self.role = ROLE_MAP.get(str(role))
        self.nav_labels = []
        self.init_slot()
        self.init_ui()

    def _build_nav(self):
        """根据角色构建 (导航名称, Window 类, kwargs) 列表。"""
        common_kwargs = {'user_role': self.role, 'username': self.username}
        if self.role == '管理员':
            return [
                ('运营总览',   AdminDashboard,        common_kwargs),
                ('图书管理',   BookManageWindow,      common_kwargs),
                ('借阅监控',   BorrowInfoWindow,      common_kwargs),
                ('阅览室管理', ReadingRoomWindow,     common_kwargs),
                ('信用与违约', CreditWindow,          common_kwargs),
                ('黑名单',     BlacklistWindow,       common_kwargs),
                ('消息回复',   MessageInfoWindow,     common_kwargs),
                ('关于',       AboutWindow,           {}),
            ]
        else:
            return [
                ('主页',       HomeWindow,            common_kwargs),
                ('找书',       BookManageWindow,      common_kwargs),
                ('我的借阅',   BorrowInfoWindow,      common_kwargs),
                ('找座位',     SeatLayoutWindow,      common_kwargs),
                ('我的预约',   ReservationWindow,     common_kwargs),
                ('我的信用',   CreditWindow,          common_kwargs),
                ('我的封禁',   BlacklistWindow,       common_kwargs),
                ('反馈',       MessageInfoUserWindow, common_kwargs),
                ('关于',       AboutWindow,           {}),
            ]

    def init_ui(self):
        self.setStyleSheet(SYS_STYLE)
        self.setWindowIcon(QIcon(APP_ICON))
        self.setWindowTitle('图书与座位管理系统')

        # ---- 顶部 Header ----
        # label 默认会被首次 currentRow 改写，先给个占位
        self.label.setText('')
        self.label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.label.setStyleSheet(
            'font-size: 20px; font-weight: 600; color: #1D1D1F; '
            'background: transparent; padding: 4px 8px;')

        # 隐藏老的提示 label，紧凑显示用户名 · 角色
        self.label_2.setVisible(False)
        self.label_4.setVisible(False)
        self.current_username_label.setText(self.username or '')
        self.current_username_label.setStyleSheet(
            'font-size: 13px; font-weight: 500; color: #1D1D1F; '
            'background: transparent; padding: 0 8px 0 6px;')
        self.current_role_label.setText(f'· {self.role}' if self.role else '')
        self.current_role_label.setStyleSheet(
            'font-size: 12px; color: #6E6E73; background: transparent;')
        self.pushButton.setText('退出')
        self.pushButton.setStyleSheet(
            'QPushButton { background: transparent; border: 1px solid #D2D2D7; '
            'border-radius: 6px; padding: 4px 14px; color: #1D1D1F; font-size: 12px;} '
            'QPushButton:hover { background-color: #F5F5F7; }')
        self.pushButton.setMinimumWidth(60)
        self.line_3.setVisible(False)

        # ---- 重建左侧导航 + 内容 stack ----
        # 清掉 ui 默认的 10 个空 item
        self.listWidget.clear()
        # 清掉 ui 默认的两个空 page
        for _ in range(self.stackedWidget.count()):
            w = self.stackedWidget.widget(0)
            self.stackedWidget.removeWidget(w)

        nav = self._build_nav()
        self.nav_labels = [item[0] for item in nav]

        for text, WinCls, kwargs in nav:
            list_item = QListWidgetItem(f'   {text}')
            self.listWidget.addItem(list_item)
            try:
                page = WinCls(**kwargs) if kwargs else WinCls()
            except Exception:
                traceback.print_exc()
                # 出错时塞一个占位，避免索引错位
                from PyQt5.QtWidgets import QWidget
                page = QWidget()
            self.stackedWidget.addWidget(page)

        self.listWidget.setCurrentRow(0)
        if self.nav_labels:
            self.label.setText(self.nav_labels[0])

    def init_slot(self):
        self.listWidget.currentItemChanged.connect(self.item_changed)
        self.pushButton.clicked.connect(self.log_out)

    def item_changed(self):
        idx = self.listWidget.currentRow()
        if idx < 0:
            return
        self.stackedWidget.setCurrentIndex(idx)
        if 0 <= idx < len(self.nav_labels):
            self.label.setText(self.nav_labels[idx])

    def log_out(self):
        self.is_change_user = True
        self.close()

    def closeEvent(self, event):
        if self.is_change_user:
            reply = QMessageBox.question(self, '消息', '确定退出当前账号吗?',
                                         QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        else:
            reply = QMessageBox.question(self, '消息', '确定退出系统吗?',
                                         QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if reply == QMessageBox.Yes:
            event.accept()
            if self.is_change_user:
                self.login_win.show()
        else:
            event.ignore()
            self.is_change_user = False


if __name__ == '__main__':
    try:
        app = QApplication(sys.argv)
        win = MainWindow(username='admin', role=0)
        win.show()
        sys.exit(app.exec())
    except Exception as e:
        print(e.args)
        traceback.print_exc()
