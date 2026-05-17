"""
文件名：reading_room_window.py
描述：阅览室管理（仅管理员）。
"""

import logging
from threading import Thread

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QIcon
from PyQt5.QtWidgets import (
    QWidget, QHeaderView, QAbstractItemView, QTableWidgetItem,
    QMessageBox, QMenu, QAction,
)

from ui.reading_room_window import Ui_Form as RoomUi
from ui.add_room_window import Ui_Form as AddRoomUi
from util.common_util import (
    APP_ICON, SYS_STYLE, get_uuid, get_current_time, msg_box, accept_box,
    DELETE_ICON, EDIT_ICON,
)
from util.dbutil import DBHelp

logger = logging.getLogger(__name__)


class AddRoomDialog(AddRoomUi, QWidget):
    done_signal = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.setupUi(self)
        self.setWindowIcon(QIcon(APP_ICON))
        self.setStyleSheet(SYS_STYLE)
        self.setWindowModality(Qt.ApplicationModal)
        self.confirm_pushButton.setProperty('class', 'Aqua')
        self.confirm_pushButton.clicked.connect(self._on_confirm)

    def _on_confirm(self):
        name = self.name_lineEdit.text().strip()
        loc = self.location_lineEdit.text().strip()
        rows = self.row_spinBox.value()
        cols = self.col_spinBox.value()
        open_t = self.open_lineEdit.text().strip() or '08:00'
        close_t = self.close_lineEdit.text().strip() or '22:00'
        if not name:
            msg_box(self, '错误', '请输入阅览室名称')
            return

        rid = get_uuid()
        db = DBHelp()
        try:
            db.insert_reading_room([
                rid, name, loc, rows, cols, open_t, close_t, 0, get_current_time(),
            ])
            seats = []
            for r in range(rows):
                for c in range(cols):
                    seats.append((
                        get_uuid(), rid,
                        f"{chr(ord('A') + r)}{c + 1:02d}",
                        r, c, 0, 0,
                    ))
            db.batch_insert_seat(seats)
            db.db_commit()
        except Exception as e:
            db.db_rollback()
            msg_box(self, '错误', f'创建失败: {e}')
            return
        finally:
            db.close()

        self.done_signal.emit()
        msg_box(self, '提示', f'创建成功，共生成 {rows * cols} 个座位')
        self.close()


class ReadingRoomWindow(RoomUi, QWidget):
    rooms_loaded_signal = pyqtSignal(list)

    def __init__(self, user_role=None, username=None):
        super().__init__()
        self.setupUi(self)
        self.user_role = user_role
        self.username = username
        self.room_ids = []
        self.add_room_win = None

        self.setWindowIcon(QIcon(APP_ICON))
        self.setStyleSheet(SYS_STYLE)
        self.refresh_pushButton.setProperty('class', 'Aqua')
        self.add_room_pushButton.setProperty('class', 'Aqua')
        self.tableWidget.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tableWidget.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tableWidget.setContextMenuPolicy(Qt.CustomContextMenu)

        # 普通用户只读，不显示新建按钮
        if self.user_role != '管理员':
            self.add_room_pushButton.setVisible(False)

        # 信号
        self.rooms_loaded_signal.connect(self._show_rooms)
        self.refresh_pushButton.clicked.connect(self._refresh)
        self.add_room_pushButton.clicked.connect(self._on_add_room)
        self.tableWidget.customContextMenuRequested.connect(self._on_right_click)
        self._refresh()

    def _refresh(self):
        Thread(target=self._load_async, daemon=True).start()

    def _load_async(self):
        try:
            db = DBHelp()
            try:
                _, rows = db.query_reading_rooms()
            finally:
                db.close()
            self.rooms_loaded_signal.emit(list(rows))
        except Exception as e:
            logger.exception('加载阅览室失败: %s', e)

    def _show_rooms(self, rows):
        self.tableWidget.setRowCount(0)
        self.room_ids = []
        for r in rows:
            row_idx = self.tableWidget.rowCount()
            self.tableWidget.insertRow(row_idx)
            self.room_ids.append(r[0])
            vals = [
                r[1], r[2] or '-', str(r[3]), str(r[4]),
                f'{r[5]} ~ {r[6]}',
                '开放' if r[7] == 0 else '关闭',
                str(r[8]),
            ]
            for i, v in enumerate(vals):
                item = QTableWidgetItem(str(v))
                item.setTextAlignment(Qt.AlignVCenter | Qt.AlignHCenter)
                self.tableWidget.setItem(row_idx, i, item)
        self.total_label.setText(f'共 {len(rows)} 个阅览室')

    def _on_add_room(self):
        self.add_room_win = AddRoomDialog()
        self.add_room_win.done_signal.connect(self._refresh)
        self.add_room_win.show()

    def _on_right_click(self, pos):
        if self.user_role != '管理员':
            return
        row_num = -1
        for i in self.tableWidget.selectionModel().selection().indexes():
            row_num = i.row()
        if row_num == -1:
            return
        menu = QMenu()
        toggle = QAction('切换 开放/关闭', menu)
        toggle.setIcon(QIcon(EDIT_ICON))
        delete = QAction('删除阅览室', menu)
        delete.setIcon(QIcon(DELETE_ICON))
        menu.addAction(toggle)
        menu.addAction(delete)
        action = menu.exec_(self.tableWidget.mapToGlobal(pos))
        room_id = self.room_ids[row_num]

        if action == toggle:
            db = DBHelp()
            try:
                row = db.query_reading_room_by_id(room_id)
                if not row:
                    return
                new_status = 0 if row[7] != 0 else 1
                db.update_reading_room_status(room_id, new_status)
                db.db_commit()
            finally:
                db.close()
            self._refresh()
        elif action == delete:
            rep = accept_box(self, '警告',
                             '删除阅览室会同时删除其全部座位与未完成的预约，确定?')
            if rep != QMessageBox.Yes:
                return
            db = DBHelp()
            try:
                db.cancel_active_reservations_of_room(room_id)
                db.delete_reading_room(room_id)
                db.db_commit()
            except Exception as e:
                db.db_rollback()
                msg_box(self, '错误', f'删除失败: {e}')
                return
            finally:
                db.close()
            msg_box(self, '提示', '删除成功')
            self._refresh()
