"""
文件名：home_window.py
描述：主页
"""

from threading import Thread
from PyQt5.QtCore import pyqtSignal, Qt, QSize
from PyQt5.QtGui import QIcon
from PyQt5.QtWidgets import QWidget, QApplication, QHeaderView, QAbstractItemView, QTableWidgetItem, QMessageBox, QMenu, \
    QAction, QLabel, QHBoxLayout
from ui.home_window import Ui_Form
from util.dbutil import DBHelp
from util.common_util import SYS_STYLE, msg_box, accept_box, DELETE_ICON, get_uuid, \
    get_current_time, MESSAGE_STATUS_MAP
from util.ui_helpers import StatCard
from view.annoucement_window import AnnouceWindow
import sys
import traceback
import requests
from PyQt5.QtGui import QPixmap

class HomeWindow(Ui_Form, QWidget):
    init_annouce_done_signal = pyqtSignal(list)
    image_loaded_signal = pyqtSignal(int, bytes)  # (row_index, image_bytes)
    dashboard_loaded_signal = pyqtSignal(dict)

    def __init__(self, user_role=None, username=None):
        super(HomeWindow, self).__init__()
        self.setupUi(self)
        self.user_role = user_role
        self.username = username
        self.add_annou_win = None
        self.annouce_info_id = []

        self._build_dashboard()
        self.init_ui()
        self.get_annouce_info()

        self.init_annouce_done_signal.connect(self.show_annouce)
        self.add_annou_pushButton.clicked.connect(self.add_annou)
        self.refresh_pushButton.clicked.connect(self.get_annouce_info)
        self.image_loaded_signal.connect(self._apply_image)
        self.dashboard_loaded_signal.connect(self._apply_dashboard)

        self.show_douban()
        self._refresh_dashboard()

    def _build_dashboard(self):
        """把 4 个统计卡片插到主 verticalLayout 最顶部。"""
        self.card_total = StatCard('馆藏总数', '--', '全馆图书种类', '#007AFF')
        self.card_today = StatCard('今日借出', '--', '过去 24 小时', '#34C759')
        self.card_mine  = StatCard('我的在借', '--', '当前未归还', '#FF9500')
        self.card_due   = StatCard('待还提醒', '--', '已经逾期', '#FF3B30')
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 8)
        row.setSpacing(12)
        for card in (self.card_total, self.card_today, self.card_mine, self.card_due):
            row.addWidget(card)
        # verticalLayout 是 ui 文件里主纵向布局
        self.verticalLayout.insertLayout(0, row)

    def _refresh_dashboard(self):
        Thread(target=self._dashboard_worker, daemon=True).start()

    def _dashboard_worker(self):
        stats = {'total': '--', 'today': '--', 'mine': '--', 'due': '--'}
        try:
            db = DBHelp()
            try:
                db._cur.execute('select count(*) from book')
                stats['total'] = db._cur.fetchone()[0]
                db._cur.execute(
                    'select count(*) from borrow_info where borrow_time >= '
                    'date_sub(now(), interval 1 day)')
                stats['today'] = db._cur.fetchone()[0]
                if self.username:
                    db._cur.execute(
                        'select count(*) from borrow_info where borrow_user=%s '
                        'and return_flag=0', (self.username,))
                    stats['mine'] = db._cur.fetchone()[0]
                    db._cur.execute(
                        'select count(*) from borrow_info where borrow_user=%s '
                        'and return_flag=0 and return_time < now()',
                        (self.username,))
                    stats['due'] = db._cur.fetchone()[0]
            finally:
                db.close()
        except Exception:
            pass
        self.dashboard_loaded_signal.emit(stats)

    def _apply_dashboard(self, stats):
        self.card_total.set_value(stats.get('total', '--'))
        self.card_today.set_value(stats.get('today', '--'))
        self.card_mine.set_value(stats.get('mine', '--'))
        self.card_due.set_value(stats.get('due', '--'))

    def init_ui(self):
        self.annou_info_tableWidget.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)  # 所有列自动拉伸，充满界面
        # self.annou_info_tableWidget.horizontalHeader().setSectionResizeMode(0, QHeaderView.Interactive)
        # self.annou_info_tableWidget.setColumnWidth(2,100)
        self.annou_info_tableWidget.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)

        self.annou_info_tableWidget.setEditTriggers(QAbstractItemView.NoEditTriggers)  # 设置不可编辑
        self.book_recommend_tableWidget.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)  # 所有列自动拉伸，充满界面
        self.book_recommend_tableWidget.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)#随内容自适应宽度
        self.book_recommend_tableWidget.setColumnWidth(0, 80)

        self.book_recommend_tableWidget.setEditTriggers(QAbstractItemView.NoEditTriggers)  # 设置不可编辑
        self.annou_info_tableWidget.setContextMenuPolicy(Qt.CustomContextMenu)#设置右击菜单
        self.annou_info_tableWidget.customContextMenuRequested.connect(self.generate_menu)  # 关联菜单


        self.add_annou_pushButton.setProperty('class', 'Aqua')
        self.add_annou_pushButton.setMinimumWidth(60)
        self.refresh_pushButton.setVisible(False)
        if self.user_role == '普通用户':
            self.add_annou_pushButton.setVisible(False)


    def show_annouce(self,annouce_info_result):
        """
        将数据显示到页面上
        :param db:
        :param res:
        :return:
        """
        # print('\n33333\n')
        # 先把原来显示的公告信息删除
        for i in range(self.annou_info_tableWidget.rowCount()):
            self.annou_info_tableWidget.removeRow(0)

        count, res = annouce_info_result[0],annouce_info_result[1]

        self.totol_annouce_label.setText('本图书馆共有公告' + str(count) + '条')

        for record in res:
            self.annou_info_tableWidget.insertRow(self.annou_info_tableWidget.rowCount())
            self.annouce_info_id.append(record[0])
            for i in range(1,4):
                item = QTableWidgetItem(str(record[i]))
                item.setTextAlignment(Qt.AlignVCenter | Qt.AlignHCenter)
                self.annou_info_tableWidget.setItem(self.annou_info_tableWidget.rowCount() - 1, i-1, item)

    def generate_menu(self, pos):
        """
        公告列表界面，生成管理员右键删除菜单
        :param pos:
        :return:
        """
        row_num = -1
        for i in self.annou_info_tableWidget.selectionModel().selection().indexes():
            row_num = i.row()
        if row_num == -1:
            return

        # 添加菜单
        menu = QMenu()
        del_action = QAction(u'删除')
        del_action.setIcon(QIcon(DELETE_ICON))
        menu.addAction(del_action)
        action = menu.exec_(self.annou_info_tableWidget.mapToGlobal(pos))

        if action == del_action:
            rep = accept_box(self, '警告', '确定删除该条消息吗?')
            if rep == QMessageBox.Yes:
                db = DBHelp()
                db.delete(table_name='annoucement', column_name='id', condition=self.annouce_info_id[row_num])
                db.db_commit()
                db.instance = None
                del db
                self.refresh_pushButton.click()
                msg_box(self, '提示', '删除消息操作成功!')

    def add_annou(self):
        '''
        添加公告槽函数，跳出窗口
        :return:
        '''
        self.add_annou_win = AnnouceWindow()
        self.add_annou_win.annouce_don_signal.connect(self.add_annou_done)
        self.add_annou_win.show()

    def add_annou_done(self):
        '''
        发公告按钮点击结束,启动刷新按钮
        :return:
        '''
        self.refresh_pushButton.click()

    def get_annouce_info(self):
        '''
        线程，一直监听是否有新的数据
        :return:
        '''
        th = Thread(target=self.annouce_info_th)
        th.start()

    def annouce_info_th(self):
        '''
        获取公告信息，并发出信号
        :return:
        '''
        db = DBHelp()
        count, res = db.query_annouce()

        self.init_annouce_done_signal.emit([count, res])
        # print(res)
        # return count, res

    def douban_info(self):
        '''
        随机获取15本推荐书籍信息，并发出信号
        :return:
        '''
        db = DBHelp()
        count, res = db.query_douban()

        #self.init_annouce_done_signal.emit([count, res])
        # print(res)
        # return count, res

    def show_douban(self):
        """
        将随机取的15本书的数据显示到页面上。
        策略：主线程秒填文本，后台线程异步下载图片，下载完成回主线程更新图标。
        """
        for i in range(self.book_recommend_tableWidget.rowCount()):
            self.book_recommend_tableWidget.removeRow(0)

        db = DBHelp()
        count, res = db.query_douban()

        # 第一阶段：主线程立即把所有文本塞进表格（瞬间完成）
        urls = []
        for row_idx, record in enumerate(res):
            self.book_recommend_tableWidget.insertRow(self.book_recommend_tableWidget.rowCount())
            for col, src_idx in [(1, 1), (2, 2), (3, 6), (4, 8)]:
                item = QTableWidgetItem(str(record[src_idx]))
                self.book_recommend_tableWidget.setItem(row_idx, col, item)
            # 图标列先放空 placeholder
            self.book_recommend_tableWidget.setItem(row_idx, 0, QTableWidgetItem())
            urls.append((row_idx, str(record[0]) if record[0] else ''))

        # 第二阶段：后台线程并发抓图，每张抓完发信号回主线程更新
        if urls:
            th = Thread(target=self._fetch_images_worker, args=(urls,), daemon=True)
            th.start()

    def _fetch_images_worker(self, urls):
        """后台线程：逐张下载图片字节，通过信号回主线程渲染。"""
        for row_idx, url in urls:
            if not url:
                continue
            try:
                resp = requests.get(url, timeout=3)
                if resp.status_code == 200 and resp.content:
                    self.image_loaded_signal.emit(row_idx, resp.content)
            except Exception:
                pass  # 单张失败不影响其他

    def _apply_image(self, row_idx, image_bytes):
        """主线程：把下载好的图片字节解码成 QPixmap 并贴到指定行。"""
        if row_idx >= self.book_recommend_tableWidget.rowCount():
            return
        pix = QPixmap()
        if not pix.loadFromData(image_bytes):
            return
        item = self.book_recommend_tableWidget.item(row_idx, 0)
        if item is None:
            item = QTableWidgetItem()
            self.book_recommend_tableWidget.setItem(row_idx, 0, item)
        item.setIcon(QIcon(pix))





if __name__ == '__main__':
    try:
        app = QApplication(sys.argv)
        win = HomeWindow('管理员')
        win.show()
        sys.exit(app.exec())
    except Exception as e:
        print(e.args)
        traceback.print_exc()
