"""
ui_helpers.py - 现代 UI 组件库

提供：
  - StatusBadge       胶囊状态徽章
  - StatCard          首页统计卡片
  - EmptyState        空状态占位
  - LoadingOverlay    加载中蒙层
  - Debouncer         防抖定时器
  - SearchBox         带防抖的即时搜索输入框
  - BookCard          图书卡片（用于网格视图）
  - make_header       顶部标题 header bar
"""

from PyQt5.QtCore import QTimer, Qt, pyqtSignal
from PyQt5.QtWidgets import (
    QWidget, QLabel, QVBoxLayout, QHBoxLayout, QPushButton,
    QFrame, QSizePolicy, QLineEdit
)


# ============ 状态色板 ============
COLOR_PALETTE = {
    'blue':   ('#E8F0FE', '#1A73E8'),
    'green':  ('#E6F4EA', '#137333'),
    'amber':  ('#FEF7E0', '#B26500'),
    'red':    ('#FCE8E6', '#C5221F'),
    'purple': ('#F3E8FD', '#8430CE'),
    'gray':   ('#EDEEF1', '#5F6368'),
}


class StatusBadge(QLabel):
    """胶囊状态徽章。color 取 COLOR_PALETTE 的 key（blue/green/amber/red/purple/gray）。"""
    def __init__(self, text, color='gray', parent=None):
        super().__init__(text, parent)
        bg, fg = COLOR_PALETTE.get(color, COLOR_PALETTE['gray'])
        self.setStyleSheet(
            f"background-color: {bg}; color: {fg}; "
            f"border-radius: 10px; padding: 2px 10px; "
            f"font-size: 12px; font-weight: 500;"
        )
        self.setAlignment(Qt.AlignCenter)
        self.setFixedHeight(22)


class StatCard(QFrame):
    """统计卡片：title + 大数字 + 副标题。set_value() 异步更新数值。"""
    def __init__(self, title, value='--', subtitle='', accent='#007AFF', parent=None):
        super().__init__(parent)
        self.setObjectName('StatCard')
        self.setStyleSheet(
            "QFrame#StatCard { background-color: #FFFFFF; "
            "border: 1px solid #E5E5EA; border-radius: 10px; }"
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(4)

        self.title_label = QLabel(title)
        self.title_label.setStyleSheet(
            'color: #6E6E73; font-size: 12px; background: transparent;')
        self.value_label = QLabel(str(value))
        self.value_label.setStyleSheet(
            f'color: {accent}; font-size: 26px; font-weight: 600; '
            f'background: transparent;')
        self.subtitle_label = QLabel(subtitle)
        self.subtitle_label.setStyleSheet(
            'color: #8E8E93; font-size: 11px; background: transparent;')

        layout.addWidget(self.title_label)
        layout.addWidget(self.value_label)
        layout.addWidget(self.subtitle_label)
        layout.addStretch()
        self.setMinimumHeight(108)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)

    def set_value(self, value):
        self.value_label.setText(str(value))

    def set_subtitle(self, subtitle):
        self.subtitle_label.setText(subtitle)


class EmptyState(QWidget):
    """空状态占位。可放在 QStackedWidget 里跟表格切换。"""
    def __init__(self, icon='', title='暂无数据', hint='', parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignCenter)
        layout.setSpacing(8)

        title_lbl = QLabel(title)
        title_lbl.setStyleSheet(
            'color: #6E6E73; font-size: 15px; font-weight: 500; '
            'background: transparent;')
        title_lbl.setAlignment(Qt.AlignCenter)

        hint_lbl = QLabel(hint)
        hint_lbl.setStyleSheet(
            'color: #8E8E93; font-size: 12px; background: transparent;')
        hint_lbl.setAlignment(Qt.AlignCenter)
        hint_lbl.setWordWrap(True)

        layout.addStretch()
        if icon:
            icon_lbl = QLabel(icon)
            icon_lbl.setStyleSheet('font-size: 40px; color: #C7C7CC; background: transparent;')
            icon_lbl.setAlignment(Qt.AlignCenter)
            layout.addWidget(icon_lbl)
        layout.addWidget(title_lbl)
        if hint:
            layout.addWidget(hint_lbl)
        layout.addStretch()


class LoadingLabel(QLabel):
    """简单的加载文案（避免引入 movie）。可放 QStackedWidget 里临时切换。"""
    def __init__(self, text='加载中...', parent=None):
        super().__init__(text, parent)
        self.setAlignment(Qt.AlignCenter)
        self.setStyleSheet(
            'color: #6E6E73; font-size: 13px; background: transparent;')


class Debouncer(QTimer):
    """防抖定时器。多次 kick() 只会在最后一次后 ms 毫秒发 triggered。"""
    triggered = pyqtSignal()

    def __init__(self, ms=300, parent=None):
        super().__init__(parent)
        self.setSingleShot(True)
        self.timeout.connect(self.triggered.emit)
        self.ms = ms

    def kick(self):
        self.start(self.ms)


class SearchBox(QLineEdit):
    """带防抖的搜索框：输入停顿 delay_ms 后发 search_triggered(text)。"""
    search_triggered = pyqtSignal(str)

    def __init__(self, placeholder='搜索...', delay_ms=300, parent=None):
        super().__init__(parent)
        self.setPlaceholderText(placeholder)
        self.setMinimumHeight(32)
        self._debouncer = Debouncer(delay_ms, self)
        self.textChanged.connect(lambda _: self._debouncer.kick())
        self._debouncer.triggered.connect(
            lambda: self.search_triggered.emit(self.text().strip()))


class BookCard(QFrame):
    """图书卡片。固定尺寸，适合 QGridLayout 排版。"""
    borrow_clicked = pyqtSignal(str, str)   # (book_id, book_name)

    def __init__(self, book_id, book_name, author, publisher, store_num,
                 user_role='普通用户', parent=None):
        super().__init__(parent)
        self.book_id = book_id
        self.book_name = book_name
        self.setObjectName('BookCard')
        self.setStyleSheet(
            "QFrame#BookCard { background-color: #FFFFFF; "
            "border: 1px solid #E5E5EA; border-radius: 10px; } "
            "QFrame#BookCard:hover { border-color: #007AFF; }")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(8)

        # 封面：首字母色块
        cover = QLabel((book_name or '?')[:1])
        cover.setStyleSheet(
            "background-color: #E8F0FE; color: #1A73E8; "
            "font-size: 44px; font-weight: 700; border-radius: 8px;")
        cover.setAlignment(Qt.AlignCenter)
        cover.setFixedHeight(120)

        title = QLabel(book_name or '')
        title.setStyleSheet(
            'color: #1D1D1F; font-size: 14px; font-weight: 600; '
            'background: transparent;')
        title.setWordWrap(True)
        title.setFixedHeight(40)

        author_lbl = QLabel(f'{author or "未知"} · {publisher or ""}')
        author_lbl.setStyleSheet(
            'color: #6E6E73; font-size: 12px; background: transparent;')
        author_lbl.setWordWrap(True)
        author_lbl.setFixedHeight(30)

        try:
            store_num_int = int(store_num) if store_num is not None else 0
        except (TypeError, ValueError):
            store_num_int = 0
        if store_num_int > 5:
            badge = StatusBadge(f'库存 {store_num_int}', 'green')
        elif store_num_int > 0:
            badge = StatusBadge(f'仅剩 {store_num_int}', 'amber')
        else:
            badge = StatusBadge('已借完', 'red')

        layout.addWidget(cover)
        layout.addWidget(title)
        layout.addWidget(author_lbl)

        bottom = QHBoxLayout()
        bottom.setContentsMargins(0, 0, 0, 0)
        bottom.addWidget(badge)
        bottom.addStretch()
        if user_role == '普通用户' and store_num_int > 0:
            borrow_btn = QPushButton('借书')
            borrow_btn.setProperty('class', 'Aqua')
            borrow_btn.setCursor(Qt.PointingHandCursor)
            borrow_btn.setFixedHeight(28)
            borrow_btn.clicked.connect(
                lambda: self.borrow_clicked.emit(self.book_id, self.book_name))
            bottom.addWidget(borrow_btn)
        layout.addLayout(bottom)

        self.setFixedSize(220, 290)


def make_header(title, username='', role=''):
    """构造一个顶部 header bar，返回 QWidget。父窗口自己 addWidget 到顶部。"""
    bar = QWidget()
    bar.setObjectName('HeaderBar')
    bar.setStyleSheet(
        "QWidget#HeaderBar { background-color: #FFFFFF; "
        "border-bottom: 1px solid #E5E5EA; }")
    layout = QHBoxLayout(bar)
    layout.setContentsMargins(20, 12, 20, 12)
    layout.setSpacing(12)

    title_lbl = QLabel(title)
    title_lbl.setStyleSheet(
        'color: #1D1D1F; font-size: 18px; font-weight: 600; background: transparent;')
    layout.addWidget(title_lbl)
    layout.addStretch()

    if username:
        avatar = QLabel((username[:1] or '?').upper())
        avatar.setStyleSheet(
            "background-color: #007AFF; color: #FFFFFF; "
            "border-radius: 14px; font-size: 13px; font-weight: 600;")
        avatar.setFixedSize(28, 28)
        avatar.setAlignment(Qt.AlignCenter)
        layout.addWidget(avatar)

        info = QLabel(f'{username}  ·  {role}' if role else username)
        info.setStyleSheet(
            'color: #1D1D1F; font-size: 13px; background: transparent;')
        layout.addWidget(info)

    return bar


# 借阅 / 预约 / 黑名单 状态 → 徽章配色
BORROW_BADGE_COLOR = {
    '未还':   'amber',
    '已还':   'green',
    '逾期':   'red',
}

RESERVATION_BADGE_COLOR = {
    '待签到':         'blue',
    '使用中':         'green',
    '暂离中':         'amber',
    '已完成':         'gray',
    '已取消':         'gray',
    '违约-未签到':    'red',
    '违约-暂离超时':  'red',
    '违约-超期':      'red',
}

BLACKLIST_BADGE_COLOR = {
    '封禁中':       'red',
    '已到期解封':   'gray',
    '已手动解封':   'gray',
}


def badge_cell(text, color='gray'):
    """生成一个居中放在表格 cell 里的胶囊徽章 widget。"""
    wrap = QWidget()
    wrap.setStyleSheet('background: transparent;')
    layout = QHBoxLayout(wrap)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setAlignment(Qt.AlignCenter)
    layout.addWidget(StatusBadge(text, color))
    return wrap
