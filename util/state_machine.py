"""
文件名：state_machine.py
描述：座位状态、预约状态及合法迁移规则定义。
"""


# ---- 座位状态 ----
class SeatStatus:
    AVAILABLE = 0      # 空闲
    RESERVED = 1       # 已预约（等待签到）
    IN_USE = 2         # 使用中
    ON_BREAK = 3       # 暂离
    MAINTENANCE = 4    # 维修

SEAT_STATUS_MAP = {
    0: '空闲', 1: '已预约', 2: '使用中', 3: '暂离', 4: '维修中',
}

SEAT_STATUS_COLOR = {
    0: '#7BCB7B',   # 绿
    1: '#FFCB6B',   # 橙
    2: '#FF6B6B',   # 红
    3: '#9AC8E8',   # 蓝
    4: '#B0B0B0',   # 灰
}


# ---- 预约状态 ----
class ReservationStatus:
    PENDING = 0          # 已预约，待签到
    ACTIVE = 1           # 已签到，使用中
    ON_LEAVE = 2         # 暂离中
    COMPLETED = 3        # 已签退
    CANCELLED = 4        # 已取消
    NO_SHOW = 5          # 违约 - 超时未签到
    LEAVE_TIMEOUT = 6    # 违约 - 暂离超时
    OVERDUE = 7          # 违约 - 超期未签退

RESERVATION_STATUS_MAP = {
    0: '待签到', 1: '使用中', 2: '暂离中', 3: '已完成', 4: '已取消',
    5: '违约-未签到', 6: '违约-暂离超时', 7: '违约-超期',
}

# 合法状态迁移
_RESERVATION_TRANSITIONS = {
    ReservationStatus.PENDING: {
        ReservationStatus.ACTIVE,
        ReservationStatus.CANCELLED,
        ReservationStatus.NO_SHOW,
    },
    ReservationStatus.ACTIVE: {
        ReservationStatus.ON_LEAVE,
        ReservationStatus.COMPLETED,
        ReservationStatus.OVERDUE,
    },
    ReservationStatus.ON_LEAVE: {
        ReservationStatus.ACTIVE,
        ReservationStatus.LEAVE_TIMEOUT,
        ReservationStatus.OVERDUE,
    },
    # 终态
    ReservationStatus.COMPLETED: set(),
    ReservationStatus.CANCELLED: set(),
    ReservationStatus.NO_SHOW: set(),
    ReservationStatus.LEAVE_TIMEOUT: set(),
    ReservationStatus.OVERDUE: set(),
}


def can_transition(from_status, to_status):
    return to_status in _RESERVATION_TRANSITIONS.get(from_status, set())


def is_terminal(status):
    return len(_RESERVATION_TRANSITIONS.get(status, set())) == 0


def is_active_status(status):
    """是否仍占用座位"""
    return status in (
        ReservationStatus.PENDING,
        ReservationStatus.ACTIVE,
        ReservationStatus.ON_LEAVE,
    )


# ---- 违约类型 ----
class ViolationType:
    NO_SHOW = 0
    LEAVE_TIMEOUT = 1
    OVERDUE = 2
    OTHER = 3

VIOLATION_TYPE_MAP = {
    0: '预约未签到', 1: '暂离超时', 2: '超期未签退', 3: '其他',
}

# 扣分模型
DEDUCT_MAP = {
    ViolationType.NO_SHOW: 10,
    ViolationType.LEAVE_TIMEOUT: 5,
    ViolationType.OVERDUE: 8,
    ViolationType.OTHER: 3,
}


# ---- 黑名单状态 ----
class BlacklistStatus:
    ACTIVE = 0          # 生效中
    AUTO_RELEASED = 1   # 到期自动解封
    MANUAL_RELEASED = 2 # 管理员手动解封

BLACKLIST_STATUS_MAP = {0: '封禁中', 1: '已到期解封', 2: '已手动解封'}


# ---- 业务参数 ----
class Config:
    """业务可调参数集中"""
    INITIAL_CREDIT = 100             # 初始信用分
    CREDIT_RESTORE_AFTER_BLACK = 60  # 解封后恢复到的分数
    BLACKLIST_THRESHOLD = 60         # 低于该分数进黑名单
    BLACKLIST_DAYS = 7               # 封禁天数
    NO_SHOW_GRACE_MINUTES = 15       # 开始时间过 N 分钟仍未签到即视为违约
    LEAVE_MAX_MINUTES = 30           # 暂离最长 N 分钟
    OVERDUE_GRACE_MINUTES = 30       # 结束时间过 N 分钟仍未签退即视为超期
    SCHEDULER_INTERVAL_SECONDS = 60  # 调度器扫描间隔
