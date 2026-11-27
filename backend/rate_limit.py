"""
进程内滑动窗口限流器

为什么放内存：当前生产是单 worker 的 Uvicorn（systemd 里只跑一个进程），
内存实现足够且不引入 Redis 依赖。以后扩成多 worker/多实例时，需要换 Redis 等共享存储，
否则每个 worker 各算各的（限流会变宽，但不会失效到完全没限制）。

键设计：`<bucket>:<client_ip>`。client_ip 取 request.client.host；
经过本机 Nginx 反代时请设置 TRUSTED_PROXIES，让 ProxyHeadersMiddleware 还原真实 IP。
"""
import threading
import time
from typing import Dict, List, Optional, Tuple

# 单个限流器最多保存多少个 key，超过后整表清理一次，避免内存无限增长
MAX_TRACKED_KEYS = 50000


class SlidingWindowLimiter:
    """按 key 维护一个时间窗口内的请求时间戳列表"""

    def __init__(self) -> None:
        self._records: Dict[str, List[float]] = {}
        self._lock = threading.Lock()

    def hit(self, key: str, limit: int, window_seconds: int) -> Tuple[bool, int]:
        """记录一次请求。

        返回 (是否允许, 建议等待秒数)。超限时不记录本次请求。
        """
        limit = int(limit)
        window_seconds = float(window_seconds)
        if limit <= 0 or window_seconds <= 0:
            return True, 0

        now = time.time()
        deadline = now - window_seconds
        with self._lock:
            recent = [t for t in self._records.get(key, []) if t >= deadline]
            if len(recent) >= limit:
                self._records[key] = recent
                # 最早一次请求滑出窗口后即可重试
                retry_after = max(1, int(window_seconds - (now - recent[0])) + 1)
                return False, retry_after

            recent.append(now)
            self._records[key] = recent
            if len(self._records) > MAX_TRACKED_KEYS:
                self._records.clear()
                self._records[key] = recent
            return True, 0

    def reset(self, key: Optional[str] = None) -> None:
        """清空某个 key 或全部记录（测试/运维用）"""
        with self._lock:
            if key is None:
                self._records.clear()
            else:
                self._records.pop(key, None)

    def tracked_keys(self) -> int:
        with self._lock:
            return len(self._records)


_limiter = SlidingWindowLimiter()


def check_rate_limit(bucket: str, client_ip: str, limit: int, window_seconds: int) -> Tuple[bool, int]:
    """限流入口：返回 (是否允许, 建议等待秒数)"""
    key = f'{bucket}:{client_ip or "unknown"}'
    return _limiter.hit(key, limit, window_seconds)


def reset_rate_limits() -> None:
    _limiter.reset()
