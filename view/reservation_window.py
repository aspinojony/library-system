"""
文件名：reservation_window.py
描述：预约记录窗口。
- 普通用户：只看自己的预约，可签到、暂离、返回、签退、取消
- 管理员：看全部预约，可右键删除
"""

import logging
from threading import Thread

from PyQt5.QtCore import Qt, pyqtSignal, QTimer
from PyQt5.QtGui import QIcon, QColor
from PyQt5.QtWidgets import (
    QWidget, QHeaderView, QAbstractItemView, QTableWidgetItem,
    QMessageBox, QMenu, QAction,
)

from ui.reservation_window import Ui_Form
from util.common_util import (
    APP_ICON, SYS_STYLE, msg_box, accept_box,
    DELETE_ICON, BORROW_BOOK, RETURN, DELAY_TIME,
)
from util.dbutil import DBHelp
from util.state_machine import (
    ReservationStatus, RESERVATION_STATUS_MAP,
)
from util.reservation_service import (
    check_in, start_break, end_break, check_out, cancel,
    ReservationError,
)

logger = logging.getLogger(__name__)


# 过滤器索引 → 内部状态集合
_FILTER_MAP = {
    0: None,
    1: {ReservationStatus.PENDING},
    2: {ReservationStatus.ACTIVE},
    3: {ReservationStatus.ON_LEAVE},
    4: {ReservationStatus.COMPLETED},
    5: {ReservationStatus.CANCELLED},
    6: {ReservationStatus.NO_SHOW, ReservationStatus.LEAVE_TIMEOUT, ReservationStatus.OVERDUE},
}


_STATUS_COLOR = {
    ReservationStatus.PENDING: '#FFF1B8',
    ReservationStatus.ACTIVE: '#A8F5AC',
    ReservationStatus.ON_LEAVE: '#9AC8E8',
    ReservationStatus.COMPLETED: '#E0E0E0',
    ReservationStatus.CANCELLED: '#E0E0E0',
    ReservationStatus.NO_SHOW: '#FFB3B3',
    ReservationStatus.LEAVE_TIMEOUT: '#FFB3B3',
    ReservationStatus.OVERDUE: '#FFB3B3',
}


class ReservationWindow(Ui_Form, QWidget):
    data_loaded_signal = pyqtSignal(list)

    def __init__(self, user_role=None, username=None):
        super().__init__()
        self.setupUi(self)
        self.user_role = user_role
        self.username = username
        self.records = []  # 原始数据

        self.setWindowIcon(QIcon(APP_ICON))
        self.setStyleSheet(SYS_STYLE)
        self.refresh_pushButton.setProperty('class', 'Aqua')
        self.tableWidget.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tableWidget.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tableWidget.setContextMenuPolicy(Qt.CustomContextMenu)

        self.data_loaded_signal.connect(self._show_records)
        self.refresh_pushButton.clicked.connect(self._refresh)
        self.filter_comboBox.currentIndexChanged.connect(lambda _: self._refresh())
        self.tableWidget.customContextMenuRequested.connect(self._on_right_click)
        self._refresh()

        # 自动刷新，让暂离倒计时/状态变更可见
        self.timer = QTimer(self)
        self.timer.setInterval(10000)
        self.timer.timeout.connect(self._refresh)
        self.timer.start()

    def _refresh(self):
        Thread(target=self._load_async, daemon=True).start()

    def _load_async(self):
        try:
            db = DBHelp()
            try:
                if self.user_role == '管理员':
                    _, rows = db.query_all_reservations()
                else:
                    _, rows = db.query_reservations_by_user(self.username)
            finally:
                db.close()
            self.data_loaded_signal.emit(list(rows))
        except Exception as e:
            logger.exception('加载预约失败: %s', e)

    def _show_records(self, rows):
        filt = _FILTER_MAP.get(self.filter_comboBox.currentIndex())
        if filt is not None:
            rows = [r for r in rows if int(r[12]) in filt]
        self.records = rows

        self.tableWidget.setRowCount(0)
        from util.ui_helpers import badge_cell, RESERVATION_BADGE_COLOR
        if not rows:
            self.total_label.setText('暂无预约记录，前往「座位预约」选一个座位试试')
            return
        for r in rows:
            row_idx = self.tableWidget.rowCount()
            self.tableWidget.insertRow(row_idx)
            status = int(r[12])
            status_text = RESERVATION_STATUS_MAP.get(status, '?')
            vals = [
                r[1],            # user_name
                r[3],            # room_id（下面替换为名字）
                r[4],            # seat_no
                str(r[6]),       # start_time
                str(r[7]),       # end_time
                str(r[8] or '-'),# check_in_time
                str(r[11] or '-'), # check_out_time
                status_text,
            ]
            for i, v in enumerate(vals):
                if i == 7:
                    self.tableWidget.setItem(row_idx, i, QTableWidgetItem(''))
                    color = RESERVATION_BADGE_COLOR.get(status_text, 'gray')
                    self.tableWidget.setCellWidget(row_idx, i, badge_cell(status_text, color))
                else:
                    item = QTableWidgetItem(str(v))
                    item.setTextAlignment(Qt.AlignVCenter | Qt.AlignHCenter)
                    self.tableWidget.setItem(row_idx, i, item)

        self.total_label.setText(f'共 {len(rows)} 条记录')
        # 补阅览室名（一次查询缓存）
        self._fill_room_names()

    def _fill_room_names(self):
        if not self.records:
            return
        room_ids = {r[3] for r in self.records}
        if not room_ids:
            return
        db = DBHelp()
        try:
            name_map = {}
            for rid in room_ids:
                row = db.query_reading_room_by_id(rid)
                if row:
                    name_map[rid] = row[1]
        finally:
            db.close()
        for i, r in enumerate(self.records):
            name = name_map.get(r[3], r[3])
            item = self.tableWidget.item(i, 1)
            if item:
                item.setText(name)

    def _on_right_click(self, pos):
        row_num = -1
        for i in self.tableWidget.selectionModel().selection().indexes():
            row_num = i.row()
        if row_num == -1:
            return
        record = self.records[row_num]
        res_id = record[0]
        status = int(record[12])
        belongs_to_user = (record[1] == self.username)

        menu = QMenu()
        if self.user_role == '管理员':
            del_act = QAction('删除记录', menu)
            del_act.setIcon(QIcon(DELETE_ICON))
            menu.addAction(del_act)
            action = menu.exec_(self.tableWidget.mapToGlobal(pos))
            if action == del_act:
                rep = accept_box(self, '警告', '确定删除该条记录?')
                if rep != QMessageBox.Yes:
                    return
                db = DBHelp()
                try:
                    db.delete('reservation', 'id', res_id)
                    db.db_commit()
                finally:
                    db.close()
                self._refresh()
            return

        # 普通用户操作菜单
        if not belongs_to_user:
            return
        if status == ReservationStatus.PENDING:
            sign_in = QAction('签到', menu); sign_in.setIcon(QIcon(BORROW_BOOK))
            cancel_act = QAction('取消预约', menu); cancel_act.setIcon(QIcon(DELETE_ICON))
            menu.addAction(sign_in); menu.addAction(cancel_act)
            action = menu.exec_(self.tableWidget.mapToGlobal(pos))
            if action == sign_in:
                self._do_action(check_in, res_id, '签到')
            elif action == cancel_act:
                rep = accept_box(self, '提示', '确定取消该预约?')
                if rep == QMessageBox.Yes:
                    self._do_action(cancel, res_id, '取消')
        elif status == ReservationStatus.ACTIVE:
            leave = QAction('暂离', menu); leave.setIcon(QIcon(DELAY_TIME))
            sign_out = QAction('签退', menu); sign_out.setIcon(QIcon(RETURN))
            menu.addAction(leave); menu.addAction(sign_out)
            action = menu.exec_(self.tableWidget.mapToGlobal(pos))
            if action == leave:
                self._do_action(start_break, res_id, '暂离', show_deadline=True)
            elif action == sign_out:
                rep = accept_box(self, '提示', '确定要签退?')
                if rep == QMessageBox.Yes:
                    self._do_action(check_out, res_id, '签退')
        elif status == ReservationStatus.ON_LEAVE:
            ret = QAction('返回（结束暂离）', menu); ret.setIcon(QIcon(BORROW_BOOK))
            sign_out = QAction('签退', menu); sign_out.setIcon(QIcon(RETURN))
            menu.addAction(ret); menu.addAction(sign_out)
            action = menu.exec_(self.tableWidget.mapToGlobal(pos))
            if action == ret:
                self._do_action(end_break, res_id, '返回')
            elif action == sign_out:
                rep = accept_box(self, '提示', '确定要签退?')
                if rep == QMessageBox.Yes:
                    self._do_action(check_out, res_id, '签退')

    def _do_action(self, fn, res_id, name, show_deadline=False):
        try:
            ret = fn(res_id, self.username)
            tip = f'{name}成功'
            if show_deadline and ret:
                tip += f'，请在 {ret.strftime("%H:%M")} 前返回，否则视为违约'
            msg_box(self, '提示', tip)
        except ReservationError as e:
            msg_box(self, '操作失败', str(e))
        except Exception as e:
            logger.exception('%s failed', name)
            msg_box(self, '错误', f'{name}失败: {e}')
        self._refresh()

    def closeEvent(self, event):
        try:
            self.timer.stop()
        except Exception:
            pass
        super().closeEvent(event)
