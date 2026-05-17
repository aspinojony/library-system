"""
文件名：scheduler_service.py
描述：后台定时任务调度。优先用 APScheduler，缺失则用 threading.Timer 兜底。
调度任务：
    - 处理超时未签到（NO_SHOW）
    - 处理暂离超时（LEAVE_TIMEOUT）
    - 处理超期未签退（OVERDUE）
    - 处理到期黑名单自动解封
"""

import threading
import logging
import time

from util.state_machine import Config
from util.reservation_service import (
    handle_no_show, handle_leave_timeout, handle_overdue,
)
from util.credit_service import auto_release_expired_blacklist

logger = logging.getLogger(__name__)

_scheduler = None
_started = False
_lock = threading.Lock()


def _tick():
    """每次扫描跑一遍全部任务，互不影响。"""
    try:
        handle_no_show()
    except Exception as e:
        logger.exception('handle_no_show 失败: %s', e)
    try:
        handle_leave_timeout()
    except Exception as e:
        logger.exception('handle_leave_timeout 失败: %s', e)
    try:
        handle_overdue()
    except Exception as e:
        logger.exception('handle_overdue 失败: %s', e)
    try:
        auto_release_expired_blacklist()
    except Exception as e:
        logger.exception('auto_release_expired_blacklist 失败: %s', e)


def _start_with_apscheduler():
    global _scheduler
    from apscheduler.schedulers.background import BackgroundScheduler
    sched = BackgroundScheduler(daemon=True)
    sched.add_job(_tick, 'interval', seconds=Config.SCHEDULER_INTERVAL_SECONDS,
                  next_run_time=None, max_instances=1, coalesce=True)
    sched.start()
    _scheduler = sched
    logger.info('APScheduler 已启动，间隔 %ds', Config.SCHEDULER_INTERVAL_SECONDS)


def _start_with_thread():
    """退路：守护线程 + sleep 循环"""

    def _loop():
        while True:
            try:
                _tick()
            except Exception as e:
                logger.exception('scheduler tick error: %s', e)
            time.sleep(Config.SCHEDULER_INTERVAL_SECONDS)

    th = threading.Thread(target=_loop, name='lib-scheduler', daemon=True)
    th.start()
    logger.info('Thread 调度器已启动，间隔 %ds', Config.SCHEDULER_INTERVAL_SECONDS)


def start_scheduler():
    """主程序启动时调用一次。"""
    global _started
    with _lock:
        if _started:
            return
        try:
            _start_with_apscheduler()
        except Exception as e:
            logger.warning('APScheduler 不可用，降级到 Thread: %s', e)
            _start_with_thread()
        _started = True


def shutdown_scheduler():
    global _scheduler, _started
    with _lock:
        if _scheduler is not None:
            try:
                _scheduler.shutdown(wait=False)
            except Exception:
                pass
        _scheduler = None
        _started = False
