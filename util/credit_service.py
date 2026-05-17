"""
文件名：credit_service.py
描述：信用分与黑名单业务。
- 信用分变更：扣分/恢复，写流水
- 自动封禁：信用分 <= 阈值 → 黑名单 N 天
- 自动解封：到期解封，恢复信用分
- 手动解封：管理员强制解封
"""

import datetime
import logging

from util.common_util import get_uuid, get_current_time
from util.dbutil import DBHelp
from util.state_machine import (
    Config, ViolationType, DEDUCT_MAP,
    BlacklistStatus,
)

logger = logging.getLogger(__name__)


def _now_dt():
    return datetime.datetime.now()


def _now_str():
    return get_current_time()


def get_user_status(user_name):
    """返回 (credit_score, blacklist_until)；如果用户不存在返回 (None, None)"""
    db = DBHelp()
    try:
        return db.get_user_credit(user_name)
    finally:
        db.close()


def is_user_in_blacklist(user_name):
    db = DBHelp()
    try:
        row = db.query_active_blacklist_of_user(user_name)
        if not row:
            return False, None
        end_time = row[4]  # end_time 列
        if isinstance(end_time, str):
            end_time = datetime.datetime.strptime(end_time, '%Y-%m-%d %H:%M:%S')
        if end_time and end_time < _now_dt():
            return False, None
        return True, row
    finally:
        db.close()


def record_violation(user_name, reservation_id, violation_type, description=''):
    """记录违约，自动扣分；若分数过低，自动加入黑名单。返回 (deduct, after_score, blacklisted)"""
    deduct = DEDUCT_MAP.get(violation_type, 0)
    db = DBHelp()
    try:
        # 当前分
        current, _ = db.get_user_credit(user_name)
        if current is None:
            return 0, None, False
        after = max(0, int(current) - deduct)
        now = _now_str()

        # 写违约
        db.insert_violation([
            get_uuid(), user_name, reservation_id, violation_type, deduct, description, now
        ])
        # 写流水
        db.insert_credit_log([
            get_uuid(), user_name, -deduct, description or '违约扣分', after, now
        ])
        # 更新用户分
        db.update_user_credit(user_name, after)

        blacklisted = False
        if after < Config.BLACKLIST_THRESHOLD:
            # 检查是否已在生效黑名单中，避免重复封禁
            existing = db.query_active_blacklist_of_user(user_name)
            if not existing:
                start = _now_dt()
                end = start + datetime.timedelta(days=Config.BLACKLIST_DAYS)
                db.insert_blacklist([
                    get_uuid(), user_name,
                    f'信用分降至 {after}，触发自动封禁',
                    start.strftime('%Y-%m-%d %H:%M:%S'),
                    end.strftime('%Y-%m-%d %H:%M:%S'),
                    BlacklistStatus.ACTIVE,
                    now,
                ])
                db.update_user_blacklist(user_name, end.strftime('%Y-%m-%d %H:%M:%S'))
                blacklisted = True

        db.db_commit()
        return deduct, after, blacklisted
    except Exception:
        db.db_rollback()
        raise
    finally:
        db.close()


def add_credit(user_name, score, reason='守约加分'):
    """加分（不超过 100）"""
    db = DBHelp()
    try:
        current, _ = db.get_user_credit(user_name)
        if current is None:
            return None
        after = min(100, int(current) + score)
        diff = after - int(current)
        if diff == 0:
            return after
        db.update_user_credit(user_name, after)
        db.insert_credit_log([
            get_uuid(), user_name, diff, reason, after, _now_str()
        ])
        db.db_commit()
        return after
    except Exception:
        db.db_rollback()
        raise
    finally:
        db.close()


def auto_release_expired_blacklist():
    """到期黑名单自动解封；恢复信用分到 CREDIT_RESTORE_AFTER_BLACK。"""
    db = DBHelp()
    released = 0
    try:
        now = _now_dt().strftime('%Y-%m-%d %H:%M:%S')
        count, rows = db.query_expired_blacklist(now)
        for r in rows:
            bl_id = r[0]
            user_name = r[1]
            db.update_blacklist_status(bl_id, BlacklistStatus.AUTO_RELEASED)
            db.update_user_blacklist(user_name, None)
            current, _ = db.get_user_credit(user_name)
            if current is not None and current < Config.CREDIT_RESTORE_AFTER_BLACK:
                db.update_user_credit(user_name, Config.CREDIT_RESTORE_AFTER_BLACK)
                db.insert_credit_log([
                    get_uuid(), user_name,
                    Config.CREDIT_RESTORE_AFTER_BLACK - int(current),
                    '黑名单到期，信用分恢复',
                    Config.CREDIT_RESTORE_AFTER_BLACK, _now_str()
                ])
            released += 1
        db.db_commit()
        if released:
            logger.info('自动解封 %d 个用户', released)
        return released
    except Exception:
        db.db_rollback()
        raise
    finally:
        db.close()


def manual_release(blacklist_id, operator='admin'):
    """管理员手动解封"""
    db = DBHelp()
    try:
        row = db.get_blacklist_by_id(blacklist_id)
        if not row:
            return False
        user_name = row[1]
        db.update_blacklist_status(blacklist_id, BlacklistStatus.MANUAL_RELEASED)
        db.update_user_blacklist(user_name, None)
        current, _ = db.get_user_credit(user_name)
        if current is not None and current < Config.CREDIT_RESTORE_AFTER_BLACK:
            db.update_user_credit(user_name, Config.CREDIT_RESTORE_AFTER_BLACK)
            db.insert_credit_log([
                get_uuid(), user_name,
                Config.CREDIT_RESTORE_AFTER_BLACK - int(current),
                f'管理员 {operator} 手动解封并恢复信用分',
                Config.CREDIT_RESTORE_AFTER_BLACK, _now_str()
            ])
        db.db_commit()
        return True
    except Exception:
        db.db_rollback()
        raise
    finally:
        db.close()
