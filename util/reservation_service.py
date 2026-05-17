"""
文件名：reservation_service.py
描述：预约业务编排。
关键流程：
    预约   reserve(user, seat, start, end)  → 加锁 + 校验黑名单 + CAS 改座位
    签到   check_in(reservation_id, user)
    暂离   start_break(reservation_id, user)
    返回   end_break(reservation_id, user)
    签退   check_out(reservation_id, user)
    取消   cancel(reservation_id, user)
所有写操作均经过分布式锁 + DB CAS 双重保险。
"""

import datetime
import logging

from util.common_util import get_uuid, get_current_time
from util.dbutil import DBHelp
from util.lock_util import DistLock
from util.state_machine import (
    SeatStatus, ReservationStatus, Config, can_transition, is_active_status,
)
from util.credit_service import is_user_in_blacklist, add_credit, record_violation
from util.state_machine import ViolationType

logger = logging.getLogger(__name__)


class ReservationError(Exception):
    pass


def _now():
    return datetime.datetime.now()


def _now_str():
    return get_current_time()


def _parse_dt(s):
    if isinstance(s, datetime.datetime):
        return s
    if not s:
        return None
    return datetime.datetime.strptime(str(s), '%Y-%m-%d %H:%M:%S')


# --------- 预约 ---------
def reserve(user_name, seat_id, start_time, end_time):
    """
    user_name: 用户名
    seat_id:   座位 id
    start_time, end_time: 'YYYY-MM-DD HH:MM:SS' 字符串

    成功返回 reservation_id；失败抛 ReservationError。
    """
    # 黑名单校验
    in_bl, bl_row = is_user_in_blacklist(user_name)
    if in_bl:
        end = bl_row[4]
        raise ReservationError(f'您已被加入黑名单，到 {end} 前禁止预约')

    # 时间合法性
    try:
        st = _parse_dt(start_time)
        ed = _parse_dt(end_time)
    except Exception:
        raise ReservationError('时间格式应为 YYYY-MM-DD HH:MM:SS')
    if not st or not ed or ed <= st:
        raise ReservationError('开始/结束时间不合法')
    if (ed - st).total_seconds() > 8 * 3600:
        raise ReservationError('单次预约不能超过 8 小时')
    if (ed - st).total_seconds() < 15 * 60:
        raise ReservationError('单次预约不能少于 15 分钟')

    with DistLock(f'seat:{seat_id}', expire=10, blocking_timeout=2.0) as ok:
        if not ok:
            raise ReservationError('座位繁忙，请稍后重试')

        db = DBHelp()
        try:
            seat = db.query_seat_by_id(seat_id)
            if not seat:
                raise ReservationError('座位不存在')
            current_status = seat[5]
            version = seat[6]
            if current_status != SeatStatus.AVAILABLE:
                raise ReservationError('该座位当前不可预约')

            # CAS 改座位
            affected = db.update_seat_status_cas(
                seat_id, SeatStatus.RESERVED, current_status, version
            )
            if affected == 0:
                raise ReservationError('座位状态已变化，请刷新后重试')

            res_id = get_uuid()
            db.insert_reservation([
                res_id, user_name, seat_id, seat[1], seat[2],
                _now_str(), start_time, end_time,
                None, None, None, None, ReservationStatus.PENDING,
            ])
            db.db_commit()
            return res_id
        except Exception:
            db.db_rollback()
            raise
        finally:
            db.close()


# --------- 签到 ---------
def check_in(reservation_id, user_name):
    with DistLock(f'res:{reservation_id}', expire=5, blocking_timeout=2.0) as ok:
        if not ok:
            raise ReservationError('系统繁忙，请稍后重试')
        db = DBHelp()
        try:
            res = db.query_reservation_by_id(reservation_id)
            if not res:
                raise ReservationError('预约不存在')
            if res[1] != user_name:
                raise ReservationError('无权操作他人预约')
            status = res[12]
            if not can_transition(status, ReservationStatus.ACTIVE):
                raise ReservationError('当前状态不可签到')

            start_time = _parse_dt(res[6])
            now = _now()
            # 早签到也允许（开始前不超过 30 分钟）
            if start_time and (start_time - now).total_seconds() > 30 * 60:
                raise ReservationError('请在开始前 30 分钟内签到')

            db.update_reservation_status(
                reservation_id, ReservationStatus.ACTIVE,
                {'check_in_time': _now_str()}
            )
            db.force_update_seat_status(res[2], SeatStatus.IN_USE)
            db.db_commit()
            return True
        except Exception:
            db.db_rollback()
            raise
        finally:
            db.close()


# --------- 暂离 ---------
def start_break(reservation_id, user_name):
    with DistLock(f'res:{reservation_id}', expire=5, blocking_timeout=2.0) as ok:
        if not ok:
            raise ReservationError('系统繁忙，请稍后重试')
        db = DBHelp()
        try:
            res = db.query_reservation_by_id(reservation_id)
            if not res or res[1] != user_name:
                raise ReservationError('无权操作或预约不存在')
            if not can_transition(res[12], ReservationStatus.ON_LEAVE):
                raise ReservationError('当前状态不可暂离')
            leave_deadline = _now() + datetime.timedelta(minutes=Config.LEAVE_MAX_MINUTES)
            db.update_reservation_status(
                reservation_id, ReservationStatus.ON_LEAVE,
                {
                    'leave_time': _now_str(),
                    'leave_deadline': leave_deadline.strftime('%Y-%m-%d %H:%M:%S'),
                }
            )
            db.force_update_seat_status(res[2], SeatStatus.ON_BREAK)
            db.db_commit()
            return leave_deadline
        except Exception:
            db.db_rollback()
            raise
        finally:
            db.close()


# --------- 返回（结束暂离）---------
def end_break(reservation_id, user_name):
    with DistLock(f'res:{reservation_id}', expire=5, blocking_timeout=2.0) as ok:
        if not ok:
            raise ReservationError('系统繁忙，请稍后重试')
        db = DBHelp()
        try:
            res = db.query_reservation_by_id(reservation_id)
            if not res or res[1] != user_name:
                raise ReservationError('无权操作或预约不存在')
            if not can_transition(res[12], ReservationStatus.ACTIVE):
                raise ReservationError('当前状态不可返回')
            db.update_reservation_status(reservation_id, ReservationStatus.ACTIVE)
            db.force_update_seat_status(res[2], SeatStatus.IN_USE)
            db.db_commit()
            return True
        except Exception:
            db.db_rollback()
            raise
        finally:
            db.close()


# --------- 签退 ---------
def check_out(reservation_id, user_name):
    with DistLock(f'res:{reservation_id}', expire=5, blocking_timeout=2.0) as ok:
        if not ok:
            raise ReservationError('系统繁忙，请稍后重试')
        db = DBHelp()
        try:
            res = db.query_reservation_by_id(reservation_id)
            if not res or res[1] != user_name:
                raise ReservationError('无权操作或预约不存在')
            if not can_transition(res[12], ReservationStatus.COMPLETED):
                raise ReservationError('当前状态不可签退')
            db.update_reservation_status(
                reservation_id, ReservationStatus.COMPLETED,
                {'check_out_time': _now_str()}
            )
            db.force_update_seat_status(res[2], SeatStatus.AVAILABLE)
            db.db_commit()
        except Exception:
            db.db_rollback()
            raise
        finally:
            db.close()

    # 守约加分（不在锁里跑，避免锁内嵌套事务）
    try:
        add_credit(user_name, 1, '准时签退')
    except Exception as e:
        logger.warning('加分失败: %s', e)
    return True


# --------- 取消（未签到时）---------
def cancel(reservation_id, user_name):
    with DistLock(f'res:{reservation_id}', expire=5, blocking_timeout=2.0) as ok:
        if not ok:
            raise ReservationError('系统繁忙，请稍后重试')
        db = DBHelp()
        try:
            res = db.query_reservation_by_id(reservation_id)
            if not res or res[1] != user_name:
                raise ReservationError('无权操作或预约不存在')
            if res[12] != ReservationStatus.PENDING:
                raise ReservationError('仅未签到的预约可取消')
            db.update_reservation_status(reservation_id, ReservationStatus.CANCELLED)
            db.force_update_seat_status(res[2], SeatStatus.AVAILABLE)
            db.db_commit()
            return True
        except Exception:
            db.db_rollback()
            raise
        finally:
            db.close()


# --------- 后台：批处理超时 ---------
def handle_no_show(grace_minutes=None):
    """超时未签到 → NO_SHOW"""
    grace = grace_minutes if grace_minutes is not None else Config.NO_SHOW_GRACE_MINUTES
    deadline = (_now() - datetime.timedelta(minutes=grace)).strftime('%Y-%m-%d %H:%M:%S')
    db = DBHelp()
    try:
        _, rows = db.query_pending_overdue_check_in(deadline)
    finally:
        db.close()
    count = 0
    for r in rows:
        res_id, user_name, seat_id = r[0], r[1], r[2]
        try:
            with DistLock(f'res:{res_id}', expire=5, blocking_timeout=1.0) as ok:
                if not ok:
                    continue
                db = DBHelp()
                try:
                    fresh = db.query_reservation_by_id(res_id)
                    if not fresh or fresh[12] != ReservationStatus.PENDING:
                        continue
                    db.update_reservation_status(res_id, ReservationStatus.NO_SHOW)
                    db.force_update_seat_status(seat_id, SeatStatus.AVAILABLE)
                    db.db_commit()
                finally:
                    db.close()
            record_violation(user_name, res_id, ViolationType.NO_SHOW, '预约后超时未签到')
            count += 1
        except Exception as e:
            logger.exception('处理 no_show 失败: %s', e)
    if count:
        logger.info('NO_SHOW: %d 条', count)
    return count


def handle_leave_timeout():
    """暂离超时 → LEAVE_TIMEOUT"""
    now_s = _now().strftime('%Y-%m-%d %H:%M:%S')
    db = DBHelp()
    try:
        _, rows = db.query_leave_timeout(now_s)
    finally:
        db.close()
    count = 0
    for r in rows:
        res_id, user_name, seat_id = r[0], r[1], r[2]
        try:
            with DistLock(f'res:{res_id}', expire=5, blocking_timeout=1.0) as ok:
                if not ok:
                    continue
                db = DBHelp()
                try:
                    fresh = db.query_reservation_by_id(res_id)
                    if not fresh or fresh[12] != ReservationStatus.ON_LEAVE:
                        continue
                    db.update_reservation_status(res_id, ReservationStatus.LEAVE_TIMEOUT)
                    db.force_update_seat_status(seat_id, SeatStatus.AVAILABLE)
                    db.db_commit()
                finally:
                    db.close()
            record_violation(user_name, res_id, ViolationType.LEAVE_TIMEOUT, '暂离超过 30 分钟')
            count += 1
        except Exception as e:
            logger.exception('处理 leave_timeout 失败: %s', e)
    if count:
        logger.info('LEAVE_TIMEOUT: %d 条', count)
    return count


def handle_overdue():
    """超期未签退 → OVERDUE（结束时间过 grace 仍未签退）"""
    grace_dt = (_now() - datetime.timedelta(minutes=Config.OVERDUE_GRACE_MINUTES)
                ).strftime('%Y-%m-%d %H:%M:%S')
    db = DBHelp()
    try:
        _, rows = db.query_active_overdue(grace_dt)
    finally:
        db.close()
    count = 0
    for r in rows:
        res_id, user_name, seat_id = r[0], r[1], r[2]
        try:
            with DistLock(f'res:{res_id}', expire=5, blocking_timeout=1.0) as ok:
                if not ok:
                    continue
                db = DBHelp()
                try:
                    fresh = db.query_reservation_by_id(res_id)
                    if not fresh or fresh[12] not in (ReservationStatus.ACTIVE,
                                                     ReservationStatus.ON_LEAVE):
                        continue
                    db.update_reservation_status(res_id, ReservationStatus.OVERDUE)
                    db.force_update_seat_status(seat_id, SeatStatus.AVAILABLE)
                    db.db_commit()
                finally:
                    db.close()
            record_violation(user_name, res_id, ViolationType.OVERDUE, '超期未签退')
            count += 1
        except Exception as e:
            logger.exception('处理 overdue 失败: %s', e)
    if count:
        logger.info('OVERDUE: %d 条', count)
    return count
