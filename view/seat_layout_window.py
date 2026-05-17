"""
文件名：seat_layout_window.py
描述：可视化选座界面。
特点：
- 网格按钮 + 状态颜色
- 选阅览室/开始时间/结束时间 → 点击空闲座位即可预约
- QTimer 每 5 秒拉取一次座位状态，实现近实时同步
- 管理员可右键将座位置为维修 / 恢复空闲
"""

import datetime
import logging
from threading import Thread

from PyQt5.QtCore import Qt, QTimer, pyqtSignal, QDateTime
from PyQt5.QtGui import QIcon
from PyQt5.QtWidgets import (
    QWidget, QPushButton, QGridLayout, QMessageBox, QMenu, QAction,
)

from ui.seat_layout_window import Ui_Form
from util.common_util import APP_ICON, SYS_STYLE, msg_box, accept_box
from util.dbutil import DBHelp
from util.state_machine import (
    SeatStatus, SEAT_STATUS_MAP, SEAT_STATUS_COLOR, Config,
)
from util.reservation_service import reserve, ReservationError
from util.credit_service import is_user_in_blacklist, get_user_status

logger = logging.getLogger(__name__)


class SeatButton(QPushButton):
    """单个座位按钮，把座位 id 和 status 挂在自己身上方便回调。"""

    def __init__(self, seat_id, seat_no, status, parent=None):
        super().__init__(seat_no, parent)
        self.seat_id = seat_id
        self.seat_no = seat_no
        self.status = status
        self.setFixedSize(70, 56)
        self.setFont(self.font())
        self.apply_style()

    def apply_style(self):
        color = SEAT_STATUS_COLOR.get(self.status, '#CCCCCC')
        self.setStyleSheet(
            f"QPushButton {{"
            f"  background-color: {color};"
            f"  color: #222;"
            f"  border-radius: 6px;"
            f"  border: 1px solid #999;"
            f"  font: 11pt '宋体';"
            f"}}"
            f"QPushButton:hover {{ border: 2px solid #333; }}"
        )
        self.setToolTip(f'{self.seat_no} - {SEAT_STATUS_MAP.get(self.status, "未知")}')


class SeatLayoutWindow(Ui_Form, QWidget):
    rooms_loaded_signal = pyqtSignal(list)
    seats_loaded_signal = pyqtSignal(int, int, list)

    def __init__(self, user_role=None, username=None):
        super().__init__()
        self.setupUi(self)
        self.user_role = user_role
        self.username = username
        self.current_room_id = None
        self.seat_buttons = {}  # seat_id -> SeatButton
        self.grid_layout = None

        self.setWindowTitle('座位预约')
        self.setWindowIcon(QIcon(APP_ICON))
        self.setStyleSheet(SYS_STYLE)
        self.refresh_pushButton.setProperty('class', 'Aqua')
        now = QDateTime.currentDateTime()
        self.start_dateTimeEdit.setDateTime(now.addSecs(5 * 60))
        self.end_dateTimeEdit.setDateTime(now.addSecs(2 * 3600))

        # 信号
        self.rooms_loaded_signal.connect(self._fill_rooms)
        self.seats_loaded_signal.connect(self._draw_seats)
        self.room_comboBox.currentIndexChanged.connect(self._on_room_changed)
        self.refresh_pushButton.clicked.connect(self._on_refresh_clicked)

        # 装初始网格容器
        self.grid_layout = QGridLayout(self.seat_container)
        self.grid_layout.setSpacing(6)

        # 启动 5 秒一次的轮询
        self.timer = QTimer(self)
        self.timer.setInterval(5000)
        self.timer.timeout.connect(self._refresh_seats_async)
        self.timer.start()

        # 异步加载阅览室
        Thread(target=self._load_rooms_async, daemon=True).start()

    # ---------- 数据加载 ----------
    def _load_rooms_async(self):
        try:
            db = DBHelp()
            try:
                _, rooms = db.query_reading_rooms()
            finally:
                db.close()
            self.rooms_loaded_signal.emit(list(rooms))
        except Exception as e:
            logger.exception('加载阅览室失败: %s', e)

    def _fill_rooms(self, rooms):
        self.room_comboBox.blockSignals(True)
        self.room_comboBox.clear()
        for r in rooms:
            # r: id, name, location, row, col, open, close, status, create_time
            text = f'{r[1]} ({r[2] or "-"})'
            if r[7] != 0:
                text += ' [关闭]'
            self.room_comboBox.addItem(text, r[0])
        self.room_comboBox.blockSignals(False)
        if rooms:
            self.current_room_id = rooms[0][0]
            self._refresh_seats_async()

    def _on_room_changed(self, idx):
        if idx < 0:
            return
        self.current_room_id = self.room_comboBox.itemData(idx)
        self._refresh_seats_async()

    def _on_refresh_clicked(self):
        self._refresh_seats_async()

    def _refresh_seats_async(self):
        if not self.current_room_id:
            return
        Thread(target=self._load_seats, args=(self.current_room_id,), daemon=True).start()

    def _load_seats(self, room_id):
        try:
            db = DBHelp()
            try:
                room = db.query_reading_room_by_id(room_id)
                if not room:
                    self.seats_loaded_signal.emit(0, 0, [])
                    return
                _, seats = db.query_seats_by_room(room_id)
            finally:
                db.close()
            self.seats_loaded_signal.emit(int(room[3]), int(room[4]), list(seats))
        except Exception as e:
            logger.exception('加载座位失败: %s', e)

    def _draw_seats(self, rows, cols, seats):
        # 清空旧 widget
        for btn in list(self.seat_buttons.values()):
            btn.setParent(None)
            btn.deleteLater()
        self.seat_buttons.clear()

        if rows == 0:
            self.status_label.setText('该阅览室没有座位')
            return

        for s in seats:
            # s: id, room_id, seat_no, row_idx, col_idx, status, version
            btn = SeatButton(s[0], s[2], int(s[5]))
            btn.clicked.connect(lambda _, sid=s[0]: self._on_seat_clicked(sid))
            btn.setContextMenuPolicy(Qt.CustomContextMenu)
            btn.customContextMenuRequested.connect(
                lambda pos, b=btn: self._on_seat_right_clicked(b, pos)
            )
            self.grid_layout.addWidget(btn, int(s[3]), int(s[4]))
            self.seat_buttons[s[0]] = btn

        total = len(seats)
        avail = sum(1 for s in seats if int(s[5]) == SeatStatus.AVAILABLE)
        self.status_label.setText(
            f'共 {total} 个座位，空闲 {avail} 个。点击空闲座位预约（彩色含义见上方图例）'
        )

    # ---------- 交互 ----------
    def _on_seat_clicked(self, seat_id):
        btn = self.seat_buttons.get(seat_id)
        if not btn:
            return
        if btn.status != SeatStatus.AVAILABLE:
            msg_box(self, '提示', f'该座位当前为「{SEAT_STATUS_MAP[btn.status]}」，无法预约')
            return

        # 黑名单/信用分前置校验，提示更友好
        in_bl, bl = is_user_in_blacklist(self.username)
        if in_bl:
            msg_box(self, '禁止预约', f'您在黑名单中，到 {bl[4]} 前禁止预约')
            return

        st = self.start_dateTimeEdit.dateTime().toString('yyyy-MM-dd HH:mm:00')
        ed = self.end_dateTimeEdit.dateTime().toString('yyyy-MM-dd HH:mm:00')
        rep = accept_box(self, '确认',
                         f'确认预约座位 {btn.seat_no}?\n开始: {st}\n结束: {ed}')
        if rep != QMessageBox.Yes:
            return

        try:
            reserve(self.username, seat_id, st, ed)
        except ReservationError as e:
            msg_box(self, '预约失败', str(e))
            return
        except Exception as e:
            logger.exception('reserve failed')
            msg_box(self, '错误', f'预约失败: {e}')
            return

        msg_box(self, '成功', '预约成功! 请在开始时间后 15 分钟内前往「我的预约」签到')
        self._refresh_seats_async()

    def _on_seat_right_clicked(self, btn, pos):
        if self.user_role != '管理员':
            return
        menu = QMenu()
        to_maint = QAction('置为维修', menu)
        to_avail = QAction('恢复空闲', menu)
        menu.addAction(to_maint)
        menu.addAction(to_avail)
        action = menu.exec_(btn.mapToGlobal(pos))
        new_status = None
        if action == to_maint:
            new_status = SeatStatus.MAINTENANCE
        elif action == to_avail:
            new_status = SeatStatus.AVAILABLE
        if new_status is None:
            return
        db = DBHelp()
        try:
            db.force_update_seat_status(btn.seat_id, new_status)
            db.db_commit()
        finally:
            db.close()
        self._refresh_seats_async()

    def closeEvent(self, event):
        try:
            self.timer.stop()
        except Exception:
            pass
        super().closeEvent(event)
