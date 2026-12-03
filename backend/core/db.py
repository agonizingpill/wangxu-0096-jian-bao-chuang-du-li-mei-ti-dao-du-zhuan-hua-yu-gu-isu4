import random
import time
from contextlib import contextmanager

import psycopg
from psycopg.errors import DeadlockDetected, LockNotAvailable, SerializationFailure
from psycopg.rows import dict_row

from core.config import DATABASE_URL


@contextmanager
def transaction():
    with psycopg.connect(DATABASE_URL, row_factory=dict_row, connect_timeout=5) as conn:
        yield conn


# 补报入库与批准并发时，锁顺序冲突可能被 PostgreSQL 死锁检测器中止；
# 整个用例在新事务里重跑即可，状态判定基于最新已提交结果，语义不变。
TRANSIENT_LOCK_ERRORS = (DeadlockDetected, SerializationFailure, LockNotAvailable)


def placement_advisory_lock(conn, placement_code: str) -> None:
    """同一导读位的“补报收妥+作废重算”与“审核换版”按位串行化。

    884302 为业务命名空间（迁移 884300、演示种子 884301 之外），
    第二段为导读位编码的哈希；事务结束自动释放。
    """
    conn.execute("SELECT pg_advisory_xact_lock(884302, hashtext(%s))", (placement_code,))


def run_write(fn, *args, attempts: int = 8, **kwargs):
    """在独立事务中执行写用例，遇到锁/死锁类瞬态错误整体重试。"""
    last_error = None
    for attempt in range(attempts):
        try:
            with transaction() as conn:
                return fn(conn, *args, **kwargs)
        except TRANSIENT_LOCK_ERRORS as exc:
            last_error = exc
            if attempt == attempts - 1:
                break
            time.sleep(min(0.02 * (attempt + 1), 0.3) + random.random() * 0.02)
    raise last_error
