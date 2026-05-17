"""
文件名：admin_dashboard.py
描述：管理员运营仪表盘。包含：
  - 5 个 KPI 卡（今日借出 / 今日归还 / 逾期未还 / 未回复消息 / 待解封黑名单）
  - 待办事项卡片（库存为 0、未回复消息、黑名单本周到期、预约违约未处理）
  - 近 7 天借阅趋势（QSS 横向柱状条）
  - 热门图书 Top 5
  - 公告管理（复用现有逻辑）
所有 SQL 查询走子线程，UI 通过 signal 更新。
"""

from threading import Thread
import logging

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QIcon
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QFrame,
    QScrollArea, QPushButton, QSizePolicy, QSpacerItem,
    QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView,
    QMenu, QAction, QMessageBox,
)

from util.dbutil import DBHelp
from util.ui_helpers import StatCard, StatusBadge
from util.common_util import DELETE_ICON, accept_box, msg_box
from view.annoucement_window import AnnouceWindow

logger = logging.getLogger(__name__)


class _Section(QFrame):
    """带标题的卡片容器。"""
    def __init__(self, title, parent=None):
        super().__init__(parent)
        self.setObjectName('Section')
        self.setStyleSheet(
            "QFrame#Section { background-color: #FFFFFF; "
            "border: 1px solid #E5E5EA; border-radius: 10px; }")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(18, 14, 18, 14)
        outer.setSpacing(10)

        title_lbl = QLabel(title)
        title_lbl.setStyleSheet(
            'color: #1D1D1F; font-size: 14px; font-weight: 600; '
            'background: transparent;')
        outer.addWidget(title_lbl)

        self.body = QVBoxLayout()
        self.body.setSpacing(6)
        outer.addLayout(self.body)


class AdminDashboard(QWidget):
    """管理员运营仪表盘。"""

    data_ready_signal = pyqtSignal(dict)
    annouce_ready_signal = pyqtSignal(list)

    def __init__(self, user_role=None, username=None, parent=None):
        super().__init__(parent)
        self.user_role = user_role
        self.username = username
        self.add_annou_win = None
        self.annouce_info_id = []

        # 主滚动容器
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        scroll.setStyleSheet('background: transparent;')

        inner = QWidget()
        inner.setStyleSheet('background: transparent;')
        self._inner_layout = QVBoxLayout(inner)
        self._inner_layout.setContentsMargins(0, 0, 0, 0)
        self._inner_layout.setSpacing(14)

        self._build_kpi_row()
        self._build_middle_row()
        self._build_announce_section()
        self._inner_layout.addStretch()

        scroll.setWidget(inner)
        wrap = QVBoxLayout(self)
        wrap.setContentsMargins(0, 0, 0, 0)
        wrap.addWidget(scroll)

        self.data_ready_signal.connect(self._apply_data)
        self.annouce_ready_signal.connect(self._render_announce)
        self.refresh()

    # ------------------ 布局 ------------------
    def _build_kpi_row(self):
        self.card_borrow_today = StatCard('今日借出', '--', '过去 24 小时', '#007AFF')
        self.card_return_today = StatCard('今日归还', '--', '过去 24 小时', '#34C759')
        self.card_overdue      = StatCard('逾期未还', '--', '需要催还', '#FF3B30')
        self.card_unreplied    = StatCard('未回复消息', '--', '用户在等', '#FF9500')
        self.card_blacklist    = StatCard('封禁中用户', '--', '本周到期可解封', '#5856D6')

        row = QHBoxLayout()
        row.setSpacing(12)
        for c in (self.card_borrow_today, self.card_return_today, self.card_overdue,
                  self.card_unreplied, self.card_blacklist):
            row.addWidget(c)
        self._inner_layout.addLayout(row)

    def _build_middle_row(self):
        # 左：待办 + 7 天趋势    右：热门图书 Top 5
        row = QHBoxLayout()
        row.setSpacing(12)

        # ---- 左列：待办 + 趋势 ----
        left_col = QVBoxLayout()
        left_col.setSpacing(12)

        self.todo_section = _Section('待办事项')
        self.todo_container = QVBoxLayout()
        self.todo_container.setSpacing(8)
        self.todo_section.body.addLayout(self.todo_container)
        left_col.addWidget(self.todo_section)

        self.trend_section = _Section('近 7 天借阅趋势')
        self.trend_container = QVBoxLayout()
        self.trend_container.setSpacing(6)
        self.trend_section.body.addLayout(self.trend_container)
        left_col.addWidget(self.trend_section)

        # ---- 右列：热门图书 ----
        right_col = QVBoxLayout()
        right_col.setSpacing(12)
        self.top_section = _Section('热门图书 Top 5')
        self.top_container = QVBoxLayout()
        self.top_container.setSpacing(8)
        self.top_section.body.addLayout(self.top_container)
        right_col.addWidget(self.top_section)
        right_col.addStretch()

        row.addLayout(left_col, 3)
        row.addLayout(right_col, 2)
        self._inner_layout.addLayout(row)

    def _build_announce_section(self):
        section = _Section('公告管理')
        self._announce_section = section

        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        self.add_annou_btn = QPushButton('发布公告')
        self.add_annou_btn.setProperty('class', 'Aqua')
        self.add_annou_btn.setCursor(Qt.PointingHandCursor)
        self.add_annou_btn.setMinimumWidth(96)
        self.add_annou_btn.clicked.connect(self._open_announce_form)
        header.addStretch()
        header.addWidget(self.add_annou_btn)
        section.body.addLayout(header)

        self.announce_table = QTableWidget()
        self.announce_table.setColumnCount(3)
        self.announce_table.setHorizontalHeaderLabels(['标题', '内容', '时间'])
        self.announce_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.announce_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.announce_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.announce_table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.announce_table.customContextMenuRequested.connect(self._announce_menu)
        self.announce_table.setMinimumHeight(240)
        section.body.addWidget(self.announce_table)

        self._inner_layout.addWidget(section)

    # ------------------ 数据加载 ------------------
    def refresh(self):
        Thread(target=self._load_worker, daemon=True).start()
        Thread(target=self._load_announce_worker, daemon=True).start()

    def _load_worker(self):
        data = {}
        try:
            db = DBHelp()
            try:
                cur = db._cur
                cur.execute(
                    'select count(*) from borrow_info '
                    'where borrow_time >= date_sub(now(), interval 1 day)')
                data['borrow_today'] = cur.fetchone()[0]

                cur.execute(
                    'select count(*) from borrow_info '
                    'where return_flag=1 and borrow_time >= date_sub(now(), interval 1 day)')
                data['return_today'] = cur.fetchone()[0]

                cur.execute(
                    'select count(*) from borrow_info '
                    'where return_flag=0 and return_time < now()')
                data['overdue'] = cur.fetchone()[0]

                cur.execute('select count(*) from message where is_replied=0')
                data['unreplied'] = cur.fetchone()[0]

                cur.execute('select count(*) from blacklist where status=0')
                data['blacklist_active'] = cur.fetchone()[0]

                cur.execute('select count(*) from book where store_number=0')
                data['no_stock'] = cur.fetchone()[0]

                cur.execute(
                    'select count(*) from blacklist '
                    'where status=0 and end_time < date_add(now(), interval 7 day)')
                data['blacklist_expire_soon'] = cur.fetchone()[0]

                cur.execute(
                    'select count(*) from reservation where status in (5,6,7)')
                data['violations_total'] = cur.fetchone()[0]

                # 7 天借阅趋势
                cur.execute(
                    "select date(borrow_time) d, count(*) c from borrow_info "
                    "where borrow_time >= date_sub(curdate(), interval 6 day) "
                    "group by date(borrow_time) order by d")
                trend = cur.fetchall()
                data['trend'] = [(str(r[0]), int(r[1])) for r in trend]

                # 热门图书 Top 5
                cur.execute(
                    "select book_name, count(*) c from borrow_info "
                    "group by book_id, book_name order by c desc limit 5")
                data['top5'] = [(r[0], int(r[1])) for r in cur.fetchall()]
            finally:
                db.close()
        except Exception as e:
            logger.exception('管理员仪表盘数据查询失败: %s', e)
        self.data_ready_signal.emit(data)

    def _load_announce_worker(self):
        try:
            db = DBHelp()
            try:
                count, rows = db.query_annouce()
            finally:
                db.close()
            self.annouce_ready_signal.emit(list(rows))
        except Exception as e:
            logger.exception('公告查询失败: %s', e)
            self.annouce_ready_signal.emit([])

    # ------------------ UI 应用 ------------------
    def _apply_data(self, d):
        self.card_borrow_today.set_value(d.get('borrow_today', '--'))
        self.card_return_today.set_value(d.get('return_today', '--'))
        self.card_overdue.set_value(d.get('overdue', '--'))
        self.card_unreplied.set_value(d.get('unreplied', '--'))
        self.card_blacklist.set_value(d.get('blacklist_active', '--'))

        # ---- 待办 ----
        self._clear_layout(self.todo_container)
        todos = []
        no_stock = d.get('no_stock', 0)
        if no_stock:
            todos.append(('amber', f'{no_stock} 本图书库存为 0，建议增补'))
        unreplied = d.get('unreplied', 0)
        if unreplied:
            todos.append(('blue', f'{unreplied} 条用户反馈待回复'))
        expire = d.get('blacklist_expire_soon', 0)
        if expire:
            todos.append(('purple', f'{expire} 个用户黑名单本周到期，可手动解封'))
        violations = d.get('violations_total', 0)
        if violations:
            todos.append(('red', f'累计 {violations} 条预约违约（系统已自动扣分）'))
        if not todos:
            empty = QLabel('暂无待办，运营顺利')
            empty.setStyleSheet('color: #8E8E93; font-size: 12px; background: transparent;')
            self.todo_container.addWidget(empty)
        else:
            for color, text in todos:
                self.todo_container.addWidget(self._make_todo_item(color, text))

        # ---- 趋势 ----
        self._clear_layout(self.trend_container)
        trend = d.get('trend') or []
        if not trend:
            empty = QLabel('近 7 天无借阅记录')
            empty.setStyleSheet('color: #8E8E93; font-size: 12px; background: transparent;')
            self.trend_container.addWidget(empty)
        else:
            max_val = max((c for _, c in trend), default=1) or 1
            for date_str, count in trend:
                self.trend_container.addWidget(self._make_bar(date_str, count, max_val))

        # ---- 热门图书 ----
        self._clear_layout(self.top_container)
        top5 = d.get('top5') or []
        if not top5:
            empty = QLabel('暂无借阅数据')
            empty.setStyleSheet('color: #8E8E93; font-size: 12px; background: transparent;')
            self.top_container.addWidget(empty)
        else:
            for rank, (name, cnt) in enumerate(top5, 1):
                self.top_container.addWidget(self._make_top_item(rank, name, cnt))

    def _render_announce(self, rows):
        self.announce_table.setRowCount(0)
        self.annouce_info_id = []
        for r in rows:
            row_idx = self.announce_table.rowCount()
            self.announce_table.insertRow(row_idx)
            self.annouce_info_id.append(r[0])
            for col, src_idx in enumerate([1, 2, 3]):
                item = QTableWidgetItem(str(r[src_idx]))
                item.setTextAlignment(Qt.AlignVCenter | Qt.AlignLeft)
                self.announce_table.setItem(row_idx, col, item)

    # ------------------ 小工具 ------------------
    def _clear_layout(self, layout):
        while layout.count():
            item = layout.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()
            else:
                sub = item.layout()
                if sub:
                    self._clear_layout(sub)

    def _make_todo_item(self, color, text):
        w = QWidget()
        w.setStyleSheet('background: transparent;')
        lay = QHBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        dot = QLabel('●')
        from util.ui_helpers import COLOR_PALETTE
        _, fg = COLOR_PALETTE.get(color, COLOR_PALETTE['gray'])
        dot.setStyleSheet(f'color: {fg}; font-size: 14px; background: transparent;')
        dot.setFixedWidth(14)
        lbl = QLabel(text)
        lbl.setStyleSheet('color: #1D1D1F; font-size: 13px; background: transparent;')
        lbl.setWordWrap(True)
        lay.addWidget(dot)
        lay.addWidget(lbl, 1)
        return w

    def _make_bar(self, date_str, count, max_val):
        w = QWidget()
        w.setStyleSheet('background: transparent;')
        lay = QHBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)

        # 日期短格式：MM-DD
        short = date_str[5:] if len(date_str) >= 10 else date_str
        date_lbl = QLabel(short)
        date_lbl.setStyleSheet('color: #6E6E73; font-size: 12px; background: transparent;')
        date_lbl.setFixedWidth(46)

        bar_track = QFrame()
        bar_track.setStyleSheet(
            'background-color: #F0F0F2; border-radius: 4px;')
        bar_track.setFixedHeight(12)
        bar_track.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        bar_inner_lay = QHBoxLayout(bar_track)
        bar_inner_lay.setContentsMargins(0, 0, 0, 0)
        bar_inner_lay.setSpacing(0)
        fill = QFrame()
        fill.setStyleSheet('background-color: #007AFF; border-radius: 4px;')
        ratio = (count / max_val) if max_val else 0
        # 不能设百分比 width，用 stretch 比例
        bar_inner_lay.addWidget(fill, max(int(ratio * 100), 1))
        bar_inner_lay.addStretch(max(100 - int(ratio * 100), 0))

        count_lbl = QLabel(str(count))
        count_lbl.setStyleSheet('color: #1D1D1F; font-size: 12px; font-weight: 500; background: transparent;')
        count_lbl.setFixedWidth(28)
        count_lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

        lay.addWidget(date_lbl)
        lay.addWidget(bar_track, 1)
        lay.addWidget(count_lbl)
        return w

    def _make_top_item(self, rank, name, cnt):
        w = QWidget()
        w.setStyleSheet('background: transparent;')
        lay = QHBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)

        rank_lbl = QLabel(str(rank))
        rank_lbl.setStyleSheet(
            'background-color: #F0F0F2; color: #1D1D1F; '
            'border-radius: 10px; font-weight: 600; font-size: 12px;')
        rank_lbl.setFixedSize(20, 20)
        rank_lbl.setAlignment(Qt.AlignCenter)

        name_lbl = QLabel(name)
        name_lbl.setStyleSheet('color: #1D1D1F; font-size: 13px; background: transparent;')
        name_lbl.setWordWrap(True)

        cnt_badge = StatusBadge(f'{cnt} 次', 'blue')
        lay.addWidget(rank_lbl)
        lay.addWidget(name_lbl, 1)
        lay.addWidget(cnt_badge)
        return w

    # ------------------ 公告操作 ------------------
    def _open_announce_form(self):
        self.add_annou_win = AnnouceWindow()
        try:
            self.add_annou_win.annouce_don_signal.connect(self.refresh)
        except Exception:
            pass
        self.add_annou_win.show()

    def _announce_menu(self, pos):
        row = -1
        for i in self.announce_table.selectionModel().selection().indexes():
            row = i.row()
        if row == -1:
            return
        menu = QMenu()
        del_action = QAction('删除公告')
        del_action.setIcon(QIcon(DELETE_ICON))
        menu.addAction(del_action)
        action = menu.exec_(self.announce_table.mapToGlobal(pos))
        if action == del_action:
            if accept_box(self, '警告', '确定删除该条公告吗?') == QMessageBox.Yes:
                ann_id = self.annouce_info_id[row]
                db = DBHelp()
                try:
                    db.delete(table_name='annoucement', column_name='id', condition=ann_id)
                    db.db_commit()
                finally:
                    db.close()
                self.refresh()
                msg_box(self, '提示', '删除公告成功')
