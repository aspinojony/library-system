"""
文件名：book_manage_window.py
描述：图书管理
"""

from threading import Thread
from PyQt5.QtCore import pyqtSignal, Qt
from PyQt5.QtGui import QIcon
from PyQt5.QtWidgets import (QWidget, QHeaderView, QTableWidgetItem,
                              QAbstractItemView, QMenu, QAction, QMessageBox,
                              QStackedWidget, QScrollArea, QGridLayout,
                              QPushButton, QVBoxLayout)
from ui.book_manage_window import Ui_Form
from util.dbutil import DBHelp
from view.add_book_window import AddBookWindow
from util.common_util import msg_box, SEARCH_CONTENT_MAP, DELETE_ICON, EDIT_ICON, BORROW_BOOK
from util.ui_helpers import BookCard, EmptyState, SearchBox
from view.book_edit_window import BookEditWindow
from view.borrow_book_window import BorrowBookWindow


class BookManageWindow(Ui_Form, QWidget):
    query_book_info_done_signal = pyqtSignal(list)

    def __init__(self, user_role=None, username=None):
        super(BookManageWindow, self).__init__()
        self.setupUi(self)
        self.user_role = user_role
        self.username = username
        self.add_book_win = None
        self.book_edit_win = None
        self.borrow_boo_win = None
        self.camera_win = None
        self.book_id = list()
        self._all_books = []          # 缓存：[(book_tuple), ...]
        self.init_ui()
        self.init_slot()
        self.init_data()

    def init_ui(self):
        self.tableWidget.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tableWidget.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tableWidget.setContextMenuPolicy(Qt.CustomContextMenu)
        self.refresh_pushButton.setProperty('class', 'Aqua')
        self.add_book_pushButton.setProperty('class', 'Aqua')
        self.search_book_pushButton.setProperty('class', 'Aqua')
        self.search_book_pushButton.setMinimumWidth(60)
        self.add_book_pushButton.setMinimumWidth(80)
        self.refresh_pushButton.setMinimumWidth(60)
        self.tableWidget.customContextMenuRequested.connect(self.generate_menu)
        if self.user_role == '普通用户':
            self.add_book_pushButton.setVisible(False)

        # ---- 即时搜索：把原 lineEdit 改造为带防抖的 SearchBox 行为 ----
        # 直接监听 textChanged + debounce
        from util.ui_helpers import Debouncer
        self._search_debouncer = Debouncer(300, self)
        self._search_debouncer.triggered.connect(self._instant_search)
        self.book_search_content_lineEdit.textChanged.connect(
            lambda _: self._search_debouncer.kick())
        self.book_search_content_lineEdit.setPlaceholderText('输入关键词搜索...')

        # ---- 表格 / 网格 切换 ----
        self.view_stack = QStackedWidget()
        # 0: 表格视图
        self.verticalLayout.removeWidget(self.tableWidget)
        self.view_stack.addWidget(self.tableWidget)
        # 1: 网格视图
        self.grid_scroll = QScrollArea()
        self.grid_scroll.setWidgetResizable(True)
        self.grid_scroll.setFrameShape(QScrollArea.NoFrame)
        self.grid_scroll.setStyleSheet('background: transparent;')
        self.grid_container = QWidget()
        self.grid_container.setStyleSheet('background: transparent;')
        self.grid_layout = QGridLayout(self.grid_container)
        self.grid_layout.setSpacing(14)
        self.grid_layout.setContentsMargins(4, 4, 4, 4)
        self.grid_layout.setAlignment(Qt.AlignTop)
        self.grid_scroll.setWidget(self.grid_container)
        self.view_stack.addWidget(self.grid_scroll)
        # 2: 空状态
        self.empty_state = EmptyState('', '暂无图书',
                                      '管理员可以点右上「添加书籍」补充新书')
        self.view_stack.addWidget(self.empty_state)
        self.verticalLayout.addWidget(self.view_stack)

        # 视图切换按钮（加到搜索栏末尾）
        self.view_mode_btn = QPushButton('网格视图')
        self.view_mode_btn.setMinimumWidth(96)
        self.view_mode_btn.setCursor(Qt.PointingHandCursor)
        self.view_mode_btn.clicked.connect(self._toggle_view_mode)
        self.horizontalLayout.addWidget(self.view_mode_btn)

        # 普通用户默认网格视图（更现代）
        if self.user_role == '普通用户':
            self.view_stack.setCurrentIndex(1)
            self.view_mode_btn.setText('表格视图')

    def _toggle_view_mode(self):
        if self.view_stack.currentIndex() == 0:
            self.view_stack.setCurrentIndex(1)
            self.view_mode_btn.setText('表格视图')
        else:
            self.view_stack.setCurrentIndex(0)
            self.view_mode_btn.setText('网格视图')
        # 空数据状态需要重新判定
        if not self._all_books:
            self.view_stack.setCurrentIndex(2)

    def generate_menu(self, pos):
        """
        借阅信息书籍列表界面，针对不同角色生成不同菜单
        """
        row_num = -1
        for i in self.tableWidget.selectionModel().selection().indexes():
            row_num = i.row()
        if row_num == -1:
            return
        if self.user_role == '管理员':
            menu = QMenu()
            edit_action = QAction(u'编辑书本')
            edit_action.setIcon(QIcon(EDIT_ICON))
            menu.addAction(edit_action)

            delete_action = QAction(u'删除书本')
            delete_action.setIcon(QIcon(DELETE_ICON))
            menu.addAction(delete_action)
            action = menu.exec_(self.tableWidget.mapToGlobal(pos))
            if action == edit_action:
                self.book_edit_win = BookEditWindow(book_info=self.tableWidget.item(row_num, 0).text())
                self.book_edit_win.show()

            if action == delete_action:
                reply = QMessageBox.warning(self, '消息', '确定删除该书籍吗?',
                                            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
                if reply == QMessageBox.Yes:
                    db = DBHelp()
                    db.delete(table_name='book', column_name='id', condition=self.book_id[row_num])
                    db.db_commit()
                    db.close()
                    self.refresh_pushButton.click()
                    msg_box(self, '提示', '删除书本操作成功!')
        else:
            menu = QMenu()
            borrow_action = QAction(u'借书')
            borrow_action.setIcon(QIcon(BORROW_BOOK))
            menu.addAction(borrow_action)
            action = menu.exec_(self.tableWidget.mapToGlobal(pos))
            if action == borrow_action:
                self._open_borrow_window(self.book_id[row_num],
                                          self.tableWidget.item(row_num, 0).text())

    def _open_borrow_window(self, book_id, book_name):
        self.borrow_boo_win = BorrowBookWindow(book_id=book_id, book_name=book_name,
                                                current_user=self.username)
        # 借完后刷新（如果借书窗口支持信号则连接）
        try:
            self.borrow_boo_win.borrow_done_signal.connect(self.refresh_pushButton.click)
        except Exception:
            pass
        self.borrow_boo_win.show()

    def init_slot(self):
        self.add_book_pushButton.clicked.connect(lambda: self.btn_slot('add'))
        self.search_book_pushButton.clicked.connect(lambda: self.btn_slot('search'))
        self.query_book_info_done_signal.connect(self.show_book)
        self.refresh_pushButton.clicked.connect(lambda: self.btn_slot('refresh'))

    def init_data(self):
        self.get_book_info()

    def show_book(self, book_info_result):
        """显示表格 + 网格双视图"""
        self.book_id = list()
        for i in range(self.tableWidget.rowCount()):
            self.tableWidget.removeRow(0)
        count = book_info_result[0]
        books = book_info_result[1]
        self.book_total_label.setText('本图书馆共有藏书 ' + str(count) + ' 本')
        self._all_books = list(books)

        # 空数据 → 显示空状态
        if not books:
            self.view_stack.setCurrentIndex(2)
            self._clear_grid()
            return

        # 表格
        for book in books:
            self.tableWidget.insertRow(self.tableWidget.rowCount())
            self.book_id.append(book[0])
            for i in range(1, 4):
                item = QTableWidgetItem(str(book[i]))
                self.tableWidget.setItem(self.tableWidget.rowCount() - 1, i - 1, item)
            item = QTableWidgetItem(str(book[-1]))
            self.tableWidget.setItem(self.tableWidget.rowCount() - 1, 3, item)
            item = QTableWidgetItem(str(book[4]))
            self.tableWidget.setItem(self.tableWidget.rowCount() - 1, 4, item)
            item = QTableWidgetItem(str(book[5]))
            self.tableWidget.setItem(self.tableWidget.rowCount() - 1, 5, item)
        for i in range(self.tableWidget.rowCount()):
            for j in range(6):
                item = self.tableWidget.item(i, j)
                if item:
                    item.setTextAlignment(Qt.AlignVCenter | Qt.AlignHCenter)

        # 网格
        self._refresh_grid(books)

        # 切回有效视图
        if self.view_stack.currentIndex() == 2:
            self.view_stack.setCurrentIndex(1 if self.user_role == '普通用户' else 0)

    def _clear_grid(self):
        while self.grid_layout.count():
            it = self.grid_layout.takeAt(0)
            w = it.widget()
            if w:
                w.deleteLater()

    def _refresh_grid(self, books):
        """4 列网格，每条记录渲染一张 BookCard。"""
        self._clear_grid()
        cols = 4
        for idx, book in enumerate(books):
            book_id = book[0]
            name = book[1]
            author = book[2]
            publisher = book[3]
            store_num = book[4]
            card = BookCard(book_id=book_id, book_name=name, author=author,
                            publisher=publisher, store_num=store_num,
                            user_role=self.user_role)
            card.borrow_clicked.connect(self._open_borrow_window)
            self.grid_layout.addWidget(card, idx // cols, idx % cols)

    def _instant_search(self):
        """搜索框防抖触发的即时搜索。空内容则全量。"""
        text = self.book_search_content_lineEdit.text().strip()
        if text == '':
            self.get_book_info()
            return
        search_type = self.search_comboBox.currentText()
        col = SEARCH_CONTENT_MAP.get(search_type)
        if not col:
            return
        Thread(target=self._search_worker, args=(col, text), daemon=True).start()

    def _search_worker(self, col, text):
        db = DBHelp()
        try:
            count, res = db.query_super(table_name='book', column_name=col, condition=text)
        finally:
            db.close()
        self.query_book_info_done_signal.emit([count, res])

    def btn_slot(self, tag):
        """添加/搜索/刷新按钮（搜索按钮保留以兼容回车触发）"""
        if tag == 'add':
            self.add_book_win = AddBookWindow()
            self.add_book_win.add_book_don_signal.connect(self.add_book_done)
            self.add_book_win.show()

        if tag == 'search':
            self._instant_search()

        if tag == 'refresh':
            self.book_search_content_lineEdit.clear()
            self.get_book_info()

    def get_book_info(self):
        Thread(target=self.book_info_th, daemon=True).start()

    def book_info_th(self):
        db = DBHelp()
        try:
            count, res = db.query_all(table_name='book')
        finally:
            db.close()
        self.query_book_info_done_signal.emit([count, res])

    def add_book_done(self):
        self.refresh_pushButton.click()
