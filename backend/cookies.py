"""
签名 Cookie 工具

为什么需要：点赞/点踩记录、投票设备标识都属于「客户端声明」的数据。
旧实现直接读用户可读写的明文 cookie（`likes=1,2,3`），于是：
  · 伪造 liked 列表就能把点赞数减成负数（实测 1 → 0 → -1）；
  · 清空 cookie 就能无限重复点赞；
  · voter_id 存在 localStorage 里，清缓存就能重复投票。
这里统一用 itsdangerous 签名：客户端可以看见值但改不动，服务端只信签名内容。
"""
import hashlib
import hmac
from typing import Any, List, Optional

from fastapi import Request, Response
from itsdangerous import URLSafeTimedSerializer

from config import get_settings

settings = get_settings()

DEFAULT_MAX_AGE_SECONDS = 30 * 24 * 60 * 60  # 30 天
MAX_TRACKED_IDS = 300  # cookie 最多记录多少个 id，避免 cookie 无限膨胀


def _serializer(salt: str) -> URLSafeTimedSerializer:
    base = (settings.SECRET_KEY or 'campuswall').encode('utf-8')
    secret = hmac.new(base, b'cookie-signing', hashlib.sha256).hexdigest()
    return URLSafeTimedSerializer(secret, salt=salt)


def cookie_secure(request: Request) -> bool:
    """HTTPS 环境给 cookie 加 Secure；本地 http 调试不加，否则浏览器不保存"""
    forwarded_proto = (request.headers.get('x-forwarded-proto') or '').lower()
    origin = (request.headers.get('origin') or '').lower()
    return (
        request.url.scheme == 'https'
        or forwarded_proto.startswith('https')
        or origin.startswith('https')
    )


def read_payload(request: Request, name: str, salt: str,
                 max_age: int = DEFAULT_MAX_AGE_SECONDS) -> Optional[Any]:
    """读取并校验签名 cookie；缺失/被篡改/过期都返回 None"""
    raw = request.cookies.get(name)
    if not raw:
        return None
    try:
        return _serializer(salt).loads(raw, max_age=max_age)
    except Exception:
        return None


def write_payload(response: Response, request: Request, name: str, payload: Any,
                  salt: str, max_age: int = DEFAULT_MAX_AGE_SECONDS) -> None:
    """写入签名 cookie（HttpOnly，前端不需要读）"""
    token = _serializer(salt).dumps(payload)
    response.set_cookie(
        key=name,
        value=token,
        max_age=max_age,
        path='/',
        httponly=True,
        samesite='lax',
        secure=cookie_secure(request),
    )


def _normalize_ids(values: Any) -> List[int]:
    if not isinstance(values, (list, tuple)):
        return []
    result: List[int] = []
    seen = set()
    for value in values:
        try:
            number = int(value)
        except (TypeError, ValueError):
            continue
        if number in seen:
            continue
        seen.add(number)
        result.append(number)
    return result[-MAX_TRACKED_IDS:]


def read_int_list(request: Request, name: str, salt: str = 'campuswall.liked') -> List[int]:
    """读取签名过的 id 列表（点赞/点踩记录）"""
    return _normalize_ids(read_payload(request, name, salt))


def write_int_list(response: Response, request: Request, name: str, ids: List[int],
                   salt: str = 'campuswall.liked',
                   max_age: int = DEFAULT_MAX_AGE_SECONDS) -> None:
    """写入签名过的 id 列表"""
    write_payload(response, request, name, _normalize_ids(ids), salt, max_age)
