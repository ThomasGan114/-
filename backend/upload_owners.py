"""
上传文件归属映射

背景：上传接口是匿名的，提交留言时只传文件名。旧逻辑只要文件存在就允许引用，
于是 A 上传的图片可以被 B 写进自己的留言/评论（内容不会变，但会嫁祸/复用附件）。

做法：
  · 上传成功后记录 `文件名 -> 上传设备ID`（设备ID来自服务端签名的 HttpOnly cookie）；
  · 提交留言/评论时校验：有归属记录的文件必须属于当前设备；
  · 兼容历史数据：没有归属记录的旧文件仍然允许引用（否则上线前的老附件全部失效）。
记录存在 backend/data/upload_owners.json（gitignore 已屏蔽），带锁 + 原子写。
"""
import json
import os
import threading
import time
from typing import Dict, Iterable, List, Optional, Tuple

from config import get_settings
from tools import write_json_atomic

settings = get_settings()

_lock = threading.Lock()


def _file_path() -> str:
    return getattr(settings, 'UPLOAD_OWNER_FILE', os.path.join('data', 'upload_owners.json'))


def _max_entries() -> int:
    return int(getattr(settings, 'UPLOAD_OWNER_MAX_ENTRIES', 20000) or 20000)


def _load() -> Dict[str, dict]:
    path = _file_path()
    if not os.path.exists(path):
        return {}
    try:
        with open(path, 'r', encoding='utf-8') as source:
            data = json.load(source)
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _save(records: Dict[str, dict]) -> None:
    path = _file_path()
    directory = os.path.dirname(os.path.abspath(path))
    if directory:
        os.makedirs(directory, exist_ok=True)
    write_json_atomic(path, records)


def record_owners(filenames: Iterable[str], owner_id: str) -> None:
    """记录一批文件的上传者（后写覆盖前写，同一文件重复上传是不同文件名）"""
    names = [str(name) for name in (filenames or []) if name]
    if not names or not owner_id:
        return
    now = time.time()
    with _lock:
        records = _load()
        for name in names:
            records[name] = {'owner': owner_id, 'ts': now}
        # 防止文件无限增长：超限时保留最新的 N 条
        if len(records) > _max_entries():
            ordered = sorted(records.items(), key=lambda item: float((item[1] or {}).get('ts') or 0), reverse=True)
            records = dict(ordered[:_max_entries()])
        _save(records)


def owner_of(filename: str) -> Optional[str]:
    with _lock:
        record = _load().get(str(filename))
    if not isinstance(record, dict):
        return None
    owner = record.get('owner')
    return owner if isinstance(owner, str) and owner else None


def filter_allowed_by_owner(filenames: Iterable[str], owner_id: Optional[str]) -> Tuple[List[str], List[str]]:
    """按上传者过滤文件名

    返回 (允许引用的文件名列表, 因归属不符被拒绝的文件名列表)。
    - 没有归属记录的旧文件：允许（兼容历史数据）
    - 有归属记录但当前设备ID不匹配：拒绝
    - 当前设备ID为空（理论上不会发生，上传时会下发 cookie）：只允许无归属的旧文件
    """
    names = [str(name) for name in (filenames or []) if name]
    if not names:
        return [], []

    with _lock:
        records = _load()

    allowed: List[str] = []
    rejected: List[str] = []
    for name in names:
        record = records.get(name)
        if not isinstance(record, dict):
            allowed.append(name)
            continue
        recorded_owner = record.get('owner')
        if owner_id and isinstance(recorded_owner, str) and recorded_owner == owner_id:
            allowed.append(name)
        elif not recorded_owner:
            # 归属信息缺失（历史脏数据），按旧文件兼容处理
            allowed.append(name)
        else:
            rejected.append(name)
    return allowed, rejected


def prune(max_age_days: int, existing_files: Optional[Iterable[str]] = None) -> int:
    """清理过期/已不存在的文件归属记录，返回删除条数"""
    deadline = time.time() - max(1, int(max_age_days)) * 24 * 60 * 60
    existing = set(existing_files) if existing_files is not None else None

    with _lock:
        records = _load()
        kept = {}
        for name, record in records.items():
            if existing is not None and name not in existing:
                continue
            ts = float((record or {}).get('ts') or 0)
            if ts and ts < deadline:
                continue
            kept[name] = record
        removed = len(records) - len(kept)
        if removed:
            _save(kept)
    return removed
