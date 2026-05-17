"""
文件名：lock_util.py
描述：分布式锁。优先使用 Redis 的 SETNX + EX 实现，连不上时降级到进程内的 threading.Lock。
注意：降级方案只能保证单进程并发安全，跨进程仍依赖数据库的乐观锁 (seat.version)。
"""

import os
import time
import uuid
import threading
import logging

logger = logging.getLogger(__name__)


class _LocalLockManager:
    """进程内备用锁。按 key 维护 lock 字典，互斥访问。"""

    def __init__(self):
        self._guard = threading.Lock()
        self._locks = {}

    def acquire(self, key, timeout):
        with self._guard:
            lock = self._locks.setdefault(key, threading.Lock())
        # threading.Lock 不支持超时? Python 3 的 Lock.acquire 支持 timeout
        return lock.acquire(timeout=timeout)

    def release(self, key):
        with self._guard:
            lock = self._locks.get(key)
        if lock and lock.locked():
            try:
                lock.release()
            except RuntimeError:
                pass


_local_mgr = _LocalLockManager()


# 尝试初始化 redis 客户端
_redis_client = None
_redis_inited = False
_REDIS_HOST = os.environ.get('REDIS_HOST', '127.0.0.1')
_REDIS_PORT = int(os.environ.get('REDIS_PORT', '6379'))
_REDIS_DB = int(os.environ.get('REDIS_DB', '0'))


def _try_init_redis():
    """惰性初始化 Redis 连接，连不上就标记不可用。"""
    global _redis_client, _redis_inited
    if _redis_inited:
        return _redis_client
    _redis_inited = True
    try:
        import redis
        client = redis.Redis(
            host=_REDIS_HOST, port=_REDIS_PORT, db=_REDIS_DB,
            socket_connect_timeout=0.5, socket_timeout=0.5,
        )
        client.ping()
        _redis_client = client
        logger.info('Redis 已连接，分布式锁启用')
    except Exception as e:
        logger.warning('Redis 不可用，降级到本地线程锁: %s', e)
        _redis_client = None
    return _redis_client


# Lua 脚本：仅当 value 匹配时才删除，避免误释放他人持有的锁
_RELEASE_SCRIPT = """
if redis.call('get', KEYS[1]) == ARGV[1] then
    return redis.call('del', KEYS[1])
else
    return 0
end
"""


class DistLock:
    """
    上下文管理器形式的分布式锁：

        with DistLock('seat:abc', expire=10) as ok:
            if not ok:
                raise RuntimeError('座位被占用，请重试')
            ...

    成功取锁时 ok 为 True。
    """

    def __init__(self, key, expire=10, blocking_timeout=2.0):
        self.key = f'lib_lock:{key}'
        self.expire = expire
        self.blocking_timeout = blocking_timeout
        self._token = uuid.uuid4().hex
        self._mode = 'local'  # 'redis' or 'local'
        self._acquired = False

    def acquire(self):
        client = _try_init_redis()
        if client is not None:
            self._mode = 'redis'
            deadline = time.time() + self.blocking_timeout
            while True:
                try:
                    ok = client.set(self.key, self._token, nx=True, ex=self.expire)
                except Exception as e:
                    logger.warning('Redis 异常，本次降级本地锁: %s', e)
                    self._mode = 'local'
                    ok = None
                    break
                if ok:
                    self._acquired = True
                    return True
                if time.time() >= deadline:
                    return False
                time.sleep(0.05)
        # local 路径
        self._mode = 'local'
        self._acquired = _local_mgr.acquire(self.key, timeout=self.blocking_timeout)
        return self._acquired

    def release(self):
        if not self._acquired:
            return
        if self._mode == 'redis':
            try:
                client = _try_init_redis()
                if client is not None:
                    client.eval(_RELEASE_SCRIPT, 1, self.key, self._token)
            except Exception as e:
                logger.warning('释放 Redis 锁失败: %s', e)
        else:
            _local_mgr.release(self.key)
        self._acquired = False

    def __enter__(self):
        return self.acquire()

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.release()
        return False
