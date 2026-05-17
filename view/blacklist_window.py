"""
文件名：blacklist_window.py
描述：黑名单管理（管理员）/ 我的黑名单状态（普通用户）。
管理员可在生效中的记录上右键「手动解封」。
"""

import logging
from threading import Thread

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QIcon, QColor
from PyQt5.QtWidgets import (
    QWidget, QHeaderView, QAbstractItemView, QTableWidgetItem,
    QMessageBox, QMenu, QAction,
)

from ui.blacklist_window import Ui_Form
from util.common_util import APP_ICON, SYS_STYLE, msg_box, accept_box
from util.dbutil import DBHelp
from util.state_machine import BLACKLIST_STATUS_MAP, BlacklistStatus
from util.credit_service import manual_release

logger = logging.getLogger(__name__)


class BlacklistWindow(Ui_Form, QWidget):
    data_loaded_signal = pyqtSignal(list)

    def __init__(self, user_role=None, username=None):
        super().__init__()
        self.setupUi(self)
        self.user_role = user_role
        self.username = username
        self.records = []

        self.setWindowIcon(QIcon(APP_ICON))
        self.setStyleSheet(SYS_STYLE)
        self.refresh_pushButton.setProperty('class', 'Aqua')
        self.tableWidget.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tableWidget.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tableWidget.setContextMenuPolicy(Qt.CustomContextMenu)

        self.data_loaded_signal.connect(self._render)
        self.refresh_pushButton.clicked.connect(self._refresh)
        self.active_only_checkBox.toggled.connect(lambda _: self._refresh())
        self.tableWidget.customContextMenuRequested.connect(self._on_right_click)
        self._refresh()

    def _refresh(self):
        Thread(target=self._load, daemon=True).start()

    def _load(self):
        try:
            db = DBHelp()
            try:
                active_only = self.active_only_checkBox.isChecked()
                _, rows = db.query_blacklist(only_active=active_only)
                if self.user_role != '管理员':
                    rows = [r for r in rows if r[1] == self.username]
            finally:
                db.close()
            self.data_loaded_signal.emit(list(rows))
        except Exception as e:
            logger.exception('加载黑名单失败: %s', e)

    def _render(self, rows):
        from util.ui_helpers import badge_cell, BLACKLIST_BADGE_COLOR
        self.records = rows
        self.tableWidget.setRowCount(0)
        for r in rows:
            row_idx = self.tableWidget.rowCount()
            self.tableWidget.insertRow(row_idx)
            status_int = int(r[5])
            status_text = BLACKLIST_STATUS_MAP.get(status_int, '?')
            cells = [
                r[1], r[2] or '-', str(r[3]), str(r[4]),
                status_text,
                str(r[6]),
            ]
            for i, v in enumerate(cells):
                if i == 4:
                    self.tableWidget.setItem(row_idx, i, QTableWidgetItem(''))
                    color = BLACKLIST_BADGE_COLOR.get(status_text, 'gray')
                    self.tableWidget.setCellWidget(row_idx, i, badge_cell(status_text, color))
                else:
                    item = QTableWidgetItem(str(v))
                    item.setTextAlignment(Qt.AlignVCenter | Qt.AlignHCenter)
                    self.tableWidget.setItem(row_idx, i, item)
        self.total_label.setText(f'共 {len(rows)} 条记录')

    def _on_right_click(self, pos):
        if self.user_role != '管理员':
            return
        row_num = -1
        for i in self.tableWidget.selectionModel().selection().indexes():
            row_num = i.row()
        if row_num == -1:
            return
        record = self.records[row_num]
        if int(record[5]) != BlacklistStatus.ACTIVE:
            return
        menu = QMenu()
        release = QAction('手动解封', menu)
        menu.addAction(release)
        action = menu.exec_(self.tableWidget.mapToGlobal(pos))
        if action == release:
            rep = accept_box(self, '确认',
                             f'确定解除对用户 {record[1]} 的封禁?\n信用分将恢复。')
            if rep != QMessageBox.Yes:
                return
            try:
                manual_release(record[0], operator=self.username)
                msg_box(self, '提示', '已解封')
            except Exception as e:
                logger.exception('manual release failed')
                msg_box(self, '错误', f'操作失败: {e}')
            self._refresh()
