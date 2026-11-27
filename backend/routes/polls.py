"""
投票相关路由（前缀 /api/polls）

数据存在 backend/polls.json（运行时数据，不入库）。

当前结构（选项数量可自定义，2–5 个）：
[
  {
    "id": "uuid",
    "title": "投票标题（纯文本，≤200 字）",
    "createdAt": "YYYY-MM-DD HH:mm:ss",
    "ended": false,
    "creator": "创建者设备ID",
    "options": [
      { "id": "opt1", "text": "选项一" },
      ...
    ],
    "voters": { "opt1": ["设备ID", ...], "opt2": [...] }
  }
]

旧数据只有固定的 approve / oppose 两项，读取时会自动归一化成：
options = [{id: "approve", text: "赞成"}, {id: "oppose", text: "反对"}]
voters  = {"approve": [...], "oppose": [...]}
因此线上已有的二元投票无需手工迁移，投票数据也不会丢。

票数不单独存计数器，而是由 voters 列表长度推导，避免计数漂移。

防重复投票：设备标识由**服务端签发**并放在签名 HttpOnly cookie 里。
早期是前端 localStorage 随机生成 voter_id 再放进请求体，清缓存/无痕就能无限重投。
"""
import json
import os
import threading
import time
import uuid
from datetime import datetime
from typing import Dict, List, Optional, Tuple

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from cookies import read_payload, write_payload

router = APIRouter()

POLLS_FILE = 'polls.json'
TITLE_MAX_LENGTH = 200

# 自定义选项限制
OPTION_MIN_COUNT = 2
OPTION_MAX_COUNT = 5
OPTION_MAX_LENGTH = 30
DEFAULT_OPTION_TEXTS = ('赞成', '反对')
LEGACY_OPTION_IDS = ('approve', 'oppose')

VOTER_COOKIE = 'poll_voter'
VOTER_COOKIE_SALT = 'campuswall.poll_voter'
VOTER_COOKIE_MAX_AGE = 365 * 24 * 60 * 60

# 发起投票的简单限流（内存实现）
# 注意：后端默认不再信任 X-Forwarded-For，经过 Netlify 反代后同一节点出来的请求
# 可能共用一个对端 IP，所以这里放宽到 20 条/分钟，避免误伤正常用户
CREATE_WINDOW_SECONDS = 60
CREATE_MAX_PER_WINDOW = 20
_create_records: Dict[str, List[float]] = {}

_lock = threading.Lock()


# ==================== 选项归一化 ====================

def _clean_text(value) -> str:
    return str(value or '').strip()


def _normalize_poll(poll: dict) -> dict:
    """把新旧两种投票结构统一成「带 options 列表」的新结构（幂等）"""
    if not isinstance(poll, dict):
        poll = {}

    raw_options = poll.get('options')
    options: List[dict] = []
    if isinstance(raw_options, list):
        for index, item in enumerate(raw_options):
            if isinstance(item, dict):
                text = _clean_text(item.get('text'))
                option_id = _clean_text(item.get('id'))
            else:
                text = _clean_text(item)
                option_id = ''
            if not text:
                continue
            options.append({
                'id': option_id or f'opt{index + 1}',
                'text': text[:OPTION_MAX_LENGTH],
            })

    # 旧数据（只有 approve / oppose）或数据损坏时回退到二元选项
    if len(options) < OPTION_MIN_COUNT:
        options = [
            {'id': 'approve', 'text': '赞成'},
            {'id': 'oppose', 'text': '反对'},
        ]

    # 选项 id 去重，避免历史脏数据导致票数串台
    seen_ids = set()
    for index, option in enumerate(options):
        if option['id'] in seen_ids:
            option['id'] = f'opt{index + 1}'
        while option['id'] in seen_ids:
            option['id'] = f'{option["id"]}_{index + 1}'
        seen_ids.add(option['id'])

    raw_voters = poll.get('voters')
    voters: Dict[str, List[str]] = {}
    for option in options:
        old_voters = raw_voters.get(option['id']) if isinstance(raw_voters, dict) else None
        voters[option['id']] = [
            voter for voter in old_voters if isinstance(voter, str)
        ] if isinstance(old_voters, list) else []

    poll['options'] = options
    poll['voters'] = voters
    return poll


def _validate_option_texts(raw_options) -> Tuple[Optional[List[str]], str]:
    """校验前端提交的选项文本，返回 (选项列表, 错误信息)"""
    if not isinstance(raw_options, list):
        return None, '选项格式不正确'

    texts = []
    for item in raw_options:
        if not isinstance(item, str):
            return None, '选项格式不正确'
        text = item.strip()
        if not text:
            return None, '选项内容不能为空'
        if len(text) > OPTION_MAX_LENGTH:
            return None, f'单个选项不能超过 {OPTION_MAX_LENGTH} 字'
        texts.append(text)

    if len(texts) < OPTION_MIN_COUNT:
        return None, f'至少需要 {OPTION_MIN_COUNT} 个选项'
    if len(texts) > OPTION_MAX_COUNT:
        return None, f'最多支持 {OPTION_MAX_COUNT} 个选项'
    if len(set(texts)) != len(texts):
        return None, '选项内容不能重复'
    return texts, ''


# ==================== 存取 ====================

def _load_polls() -> List[dict]:
    if not os.path.exists(POLLS_FILE):
        return []
    try:
        with open(POLLS_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except (OSError, json.JSONDecodeError):
        return []
    if not isinstance(data, list):
        return []
    polls = []
    for poll in data:
        if isinstance(poll, dict) and poll.get('id'):
            polls.append(_normalize_poll(poll))
    return polls


def _save_polls(polls: List[dict]) -> None:
    """先写临时文件再替换，避免写一半导致文件损坏"""
    tmp = POLLS_FILE + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(polls, f, ensure_ascii=False, indent=2)
    os.replace(tmp, POLLS_FILE)


def _voters_of(poll: dict) -> dict:
    """返回投票的 voters 字典，并保证每个选项都有列表"""
    poll = _normalize_poll(poll)
    voters = poll['voters']
    for option in poll['options']:
        voters.setdefault(option['id'], [])
    return voters


def _to_public(poll: dict, voter_id: str = '') -> dict:
    """转成前端需要的结构（票数由 voters 列表长度推导）"""
    poll = _normalize_poll(poll)
    voters = poll['voters']
    options = [
        {'id': option['id'], 'text': option['text'], 'count': len(voters.get(option['id'], []))}
        for option in poll['options']
    ]
    total = sum(option['count'] for option in options)

    my_vote = None
    if voter_id:
        for option in options:
            if voter_id in voters.get(option['id'], []):
                my_vote = option['id']
                break

    public = {
        'id': poll.get('id'),
        'title': poll.get('title', ''),
        'createdAt': poll.get('createdAt', ''),
        'ended': bool(poll.get('ended')),
        'options': options,
        'total': total,
        'myVote': my_vote,
        # 兼容旧版前端：只有旧二元投票才有这两个字段
        'approve': len(voters.get('approve', [])),
        'oppose': len(voters.get('oppose', [])),
    }
    return public


def _is_create_rate_limited(client_ip: str) -> bool:
    now = time.time()
    recent = [t for t in _create_records.get(client_ip, []) if now - t < CREATE_WINDOW_SECONDS]
    if len(recent) >= CREATE_MAX_PER_WINDOW:
        _create_records[client_ip] = recent
        return True
    recent.append(now)
    _create_records[client_ip] = recent
    # 清理过期记录，避免 _create_records 随不同 IP 无限增长（内存泄漏）
    if len(_create_records) > 2000:
        deadline = now - CREATE_WINDOW_SECONDS
        for key in list(_create_records.keys()):
            kept = [t for t in _create_records[key] if t >= deadline]
            if kept:
                _create_records[key] = kept
            else:
                _create_records.pop(key, None)
    return False


# ==================== 请求体解析 ====================

async def _read_body(request: Request) -> dict:
    """手动解析 JSON 请求体：字段缺失/格式不对时给出中文提示，而不是 FastAPI 的 422"""
    try:
        body = await request.json()
    except Exception:
        return {}
    return body if isinstance(body, dict) else {}


# ==================== 接口 ====================

def _voter_from_cookie(request: Request) -> Optional[str]:
    """读取服务端签发的投票设备标识（签名 cookie，客户端改不了）"""
    payload = read_payload(request, VOTER_COOKIE, VOTER_COOKIE_SALT, VOTER_COOKIE_MAX_AGE)
    if isinstance(payload, dict):
        voter_id = payload.get('id')
        if isinstance(voter_id, str) and 8 <= len(voter_id) <= 64:
            return voter_id
    return None


def _ensure_voter_cookie(response, request: Request, voter_id: str) -> None:
    write_payload(
        response, request, VOTER_COOKIE, {'id': voter_id},
        VOTER_COOKIE_SALT, VOTER_COOKIE_MAX_AGE,
    )


@router.get('')
async def list_polls(request: Request, voter_id: str = ''):
    """投票列表（返回当前设备投过什么）"""
    with _lock:
        polls = _load_polls()
    polls.sort(key=lambda p: p.get('createdAt', ''), reverse=True)

    current_voter = _voter_from_cookie(request)
    is_new = current_voter is None
    if is_new:
        current_voter = uuid.uuid4().hex

    response = JSONResponse(content={
        "success": True,
        "polls": [_to_public(p, current_voter or '') for p in polls],
    })
    if is_new and current_voter:
        _ensure_voter_cookie(response, request, current_voter)
    return response


@router.post('')
async def create_poll(request: Request):
    """发起投票：标题 + 2–5 个自定义选项（不传 options 时默认为赞成/反对）"""
    body = await _read_body(request)
    title = _clean_text(body.get('title'))

    # 先校验再计限流，避免「手滑提交空内容」白白消耗配额
    if not title:
        return {"success": False, "error": "请输入投票内容"}
    if len(title) > TITLE_MAX_LENGTH:
        return {"success": False, "error": f"投票内容不能超过 {TITLE_MAX_LENGTH} 字"}

    raw_options = body.get('options')
    if raw_options is None:
        # 兼容旧版前端：只传 title 时仍然创建二元投票
        option_texts = list(DEFAULT_OPTION_TEXTS)
        option_ids = list(LEGACY_OPTION_IDS)
    else:
        option_texts, option_error = _validate_option_texts(raw_options)
        if option_texts is None:
            return {"success": False, "error": option_error}
        option_ids = [f'opt{index + 1}' for index in range(len(option_texts))]

    client_ip = request.client.host if request.client else 'unknown'
    if _is_create_rate_limited(client_ip):
        return {"success": False, "error": f"发起过于频繁，请 {CREATE_WINDOW_SECONDS} 秒后再试"}

    creator_id = _voter_from_cookie(request) or uuid.uuid4().hex

    poll = {
        'id': uuid.uuid4().hex,
        'title': title,
        'createdAt': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'ended': False,
        'creator': creator_id,
        'options': [
            {'id': option_id, 'text': text}
            for option_id, text in zip(option_ids, option_texts)
        ],
        'voters': {option_id: [] for option_id in option_ids},
    }

    with _lock:
        polls = _load_polls()
        polls.append(poll)
        _save_polls(polls)

    response = JSONResponse(content={"success": True, "poll": _to_public(poll, creator_id)})
    _ensure_voter_cookie(response, request, creator_id)
    return response


# ==================== 管理员接口：投票管理 ====================

def _admin_actor(request: Request):
    """校验管理员会话与 manage_polls 权限；返回 (用户名, 错误响应)"""
    from .admin import check_permission, get_admin_user_permissions, get_admin_username

    username = get_admin_username(request)
    if not username:
        return None, JSONResponse(status_code=401, content={"success": False, "error": "未登录或登录过期"})
    if not check_permission(get_admin_user_permissions(username), 'manage_polls'):
        return None, JSONResponse(status_code=403, content={"success": False, "error": "无权限"})
    return username, None


@router.get('/admin/list')
async def admin_list_polls(request: Request):
    """后台：查看全部投票（含已结束）"""
    actor, denied = _admin_actor(request)
    if denied is not None:
        return denied
    with _lock:
        polls = _load_polls()
    polls.sort(key=lambda p: p.get('createdAt', ''), reverse=True)
    return {"success": True, "polls": [_to_public(p) for p in polls]}


@router.post('/admin/{poll_id}/end')
async def admin_set_poll_ended(poll_id: str, request: Request):
    """后台：结束 / 重新开启投票"""
    actor, denied = _admin_actor(request)
    if denied is not None:
        return denied

    body = await _read_body(request)
    ended = bool(body.get('ended', True))

    with _lock:
        polls = _load_polls()
        poll = next((p for p in polls if p.get('id') == poll_id), None)
        if poll is None:
            return {"success": False, "error": "投票不存在"}
        poll['ended'] = ended
        _save_polls(polls)

    try:
        from datetime import datetime as _dt
        from tools import log_admin_data
        action = '结束' if ended else '重新开启'
        log_admin_data(f"{_dt.now().strftime('%Y-%m-%d %H:%M:%S')}    {actor}{action}了投票 {poll_id}")
    except Exception:  # noqa: BLE001 - 日志失败不影响操作
        pass

    return {"success": True, "poll": _to_public(poll)}


@router.post('/admin/{poll_id}/delete')
async def admin_delete_poll(poll_id: str, request: Request):
    """后台：删除投票（用于清理垃圾投票）"""
    actor, denied = _admin_actor(request)
    if denied is not None:
        return denied

    with _lock:
        polls = _load_polls()
        target = next((p for p in polls if p.get('id') == poll_id), None)
        if target is None:
            return {"success": False, "error": "投票不存在"}
        polls = [p for p in polls if p.get('id') != poll_id]
        _save_polls(polls)

    try:
        from datetime import datetime as _dt
        from tools import log_admin_data
        log_admin_data(f"{_dt.now().strftime('%Y-%m-%d %H:%M:%S')}    {actor}删除了投票 {poll_id}")
    except Exception:  # noqa: BLE001
        pass

    return {"success": True}


@router.post('/{poll_id}/vote')
async def vote_poll(poll_id: str, request: Request):
    """投票：choice 为选项 id，同一设备在同一个投票里只能投一次"""
    body = await _read_body(request)
    choice = _clean_text(body.get('choice'))

    # 设备标识只认服务端签发的 cookie；请求体里的 voter_id 不再作为去重依据
    voter_id = _voter_from_cookie(request) or uuid.uuid4().hex

    with _lock:
        polls = _load_polls()
        poll = next((p for p in polls if p.get('id') == poll_id), None)
        if poll is None:
            return {"success": False, "error": "投票不存在"}

        option_ids = [option['id'] for option in poll['options']]
        if choice not in option_ids:
            return {"success": False, "error": "无效的投票选项"}

        voters = _voters_of(poll)
        if any(voter_id in voters.get(option_id, []) for option_id in option_ids):
            return {"success": False, "error": "你已经投过票了"}
        if poll.get('ended'):
            return {"success": False, "error": "该投票已结束"}

        voters[choice].append(voter_id)
        _save_polls(polls)

    response = JSONResponse(content={"success": True, "poll": _to_public(poll, voter_id)})
    _ensure_voter_cookie(response, request, voter_id)
    return response
