"""
文件名：credit_window.py
描述：信用分与违约展示页。
- 普通用户：看自己的信用分与违约记录
- 管理员：默认看全部，可在标题旁切换用户
"""

import logging
from threading import Thread

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QIcon, QColor
from PyQt5.QtWidgets import (
    QWidget, QHeaderView, QAbstractItemView, QTableWidgetItem,
)

from ui.credit_window import Ui_Form
from util.common_util import APP_ICON, SYS_STYLE
from util.dbutil import DBHelp
from util.state_machine import VIOLATION_TYPE_MAP, Config
from util.credit_service import get_user_status, is_user_in_blacklist

logger = logging.getLogger(__name__)


class CreditWindow(Ui_Form, QWidget):
    data_loaded_signal = pyqtSignal(dict)

    def __init__(self, user_role=None, username=None):
        super().__init__()
        self.setupUi(self)
        self.user_role = user_role
        self.username = username
        self.setWindowIcon(QIcon(APP_ICON))
        self.setStyleSheet(SYS_STYLE)
        for tw in (self.credit_tableWidget, self.violation_tableWidget):
            tw.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
            tw.setEditTriggers(QAbstractItemView.NoEditTriggers)

        self.data_loaded_signal.connect(self._render)
        self._refresh()

    def _refresh(self):
        Thread(target=self._load, daemon=True).start()

    def _load(self):
        try:
            db = DBHelp()
            try:
                target = None if self.user_role == '管理员' else self.username
                _, credits = db.query_credit_logs(target)
                _, viols = db.query_violations(target)
            finally:
                db.close()
            score, until = get_user_status(self.username)
            in_bl, bl_row = is_user_in_blacklist(self.username)
            self.data_loaded_signal.emit({
                'score': score, 'until': until,
                'in_bl': in_bl, 'bl_row': bl_row,
                'credits': list(credits), 'viols': list(viols),
            })
        except Exception as e:
            logger.exception('加载失败: %s', e)

    def _render(self, data):
        score = data.get('score')
        if self.user_role == '管理员':
            header = f'管理员视图 — 信用阈值 {Config.BLACKLIST_THRESHOLD}，封禁 {Config.BLACKLIST_DAYS} 天'
        else:
            header = f'用户 {self.username} 当前信用分: {score if score is not None else "?"}'
            if data.get('in_bl'):
                bl = data['bl_row']
                header += f'  ⚠ 黑名单中（至 {bl[4]}）'
            else:
                header += '  ✓ 正常状态'
        self.header_label.setText(header)

        # 信用流水
        credits = data['credits']
        self.credit_tableWidget.setRowCount(0)
        for r in credits:
            row_idx = self.credit_tableWidget.rowCount()
            self.credit_tableWidget.insertRow(row_idx)
            change = int(r[2])
            cells = [
                f"{'+' if change >= 0 else ''}{change}",
                str(r[3]), str(r[4]), str(r[5]),
            ]
            for i, v in enumerate(cells):
                item = QTableWidgetItem(v)
                item.setTextAlignment(Qt.AlignVCenter | Qt.AlignHCenter)
                if i == 0:
                    item.setForeground(QColor('#197D32' if change >= 0 else '#C0392B'))
                self.credit_tableWidget.setItem(row_idx, i, item)

        # 违约
        viols = data['viols']
        self.violation_tableWidget.setRowCount(0)
        for r in viols:
            row_idx = self.violation_tableWidget.rowCount()
            self.violation_tableWidget.insertRow(row_idx)
            cells = [
                VIOLATION_TYPE_MAP.get(int(r[3]), '?'),
                str(r[4]), str(r[5] or '-'), str(r[6]),
            ]
            for i, v in enumerate(cells):
                item = QTableWidgetItem(v)
                item.setTextAlignment(Qt.AlignVCenter | Qt.AlignHCenter)
                self.violation_tableWidget.setItem(row_idx, i, item)
