"""
管理员相关路由
"""
import os
import json
import uuid
import re
import hmac
import hashlib
import logging
import threading
import time
import shutil
from datetime import datetime
from typing import Optional, List, Dict

from fastapi import APIRouter, Request, Form, File, UploadFile, Depends, HTTPException, Cookie
from fastapi.responses import JSONResponse, FileResponse, HTMLResponse, RedirectResponse
from itsdangerous import URLSafeTimedSerializer

from config import get_settings
from cookies import read_int_list
from tools import log_admin_data, write_json_atomic
from deps import get_message_manager

settings = get_settings()
router = APIRouter()
logger = logging.getLogger(__name__)

# 缩略图目录（留言删除时一并清理）
TINY_FOLDER = os.path.join('static', 'tiny_files')


# ==================== 留言/评论删除后清理附件 ====================

def collect_files_of_message(message: dict) -> List[str]:
    """收集一条留言自身 + 它下面评论所引用的文件名"""
    if not isinstance(message, dict):
        return []
    names = []
    for name in (message.get('files') or []):
        if isinstance(name, str) and name:
            names.append(name)
    for comment in (message.get('comments') or []):
        if isinstance(comment, dict):
            for name in (comment.get('files') or []):
                if isinstance(name, str) and name:
                    names.append(name)
    return names


def collect_referenced_files(mm, exclude_message_id=None, exclude_comment_id=None) -> set:
    """当前仍被引用的所有文件名。

    基于内存里的消息列表统计，并显式排除"正在被删除"的对象：
    数据库写入是异步的，删完立刻查库那条记录可能还在，会把附件误判成"仍被引用"。
    """
    referenced = set()
    for message in (mm.get_all_messages() or []):
        if exclude_message_id is not None and message.get('id') == exclude_message_id:
            if exclude_comment_id is None:
                continue  # 整条留言要删掉，它的文件都不算引用
            # 只删其中一条评论：留言自身的文件仍算引用，评论里跳过被删的那条
            for name in (message.get('files') or []):
                if isinstance(name, str) and name:
                    referenced.add(name)
            for comment in (message.get('comments') or []):
                if comment.get('id') == exclude_comment_id:
                    continue
                for name in (comment.get('files') or []):
                    if isinstance(name, str) and name:
                        referenced.add(name)
            continue
        referenced.update(collect_files_of_message(message))
    return referenced


def delete_unreferenced_files(names: List[str], referenced: set) -> List[str]:
    """删除不再被任何留言/评论引用的原文件与缩略图，返回实际删除的文件名"""
    deleted = []
    for name in set(names):
        # 只接受纯文件名，避免 ../ 之类的路径穿越
        if not isinstance(name, str) or not name or os.path.basename(name) != name:
            continue
        if name in referenced:
            continue  # 还被别的留言/评论引用，不能删
        for folder in (settings.UPLOAD_FOLDER, TINY_FOLDER):
            path = os.path.join(folder, name)
            try:
                if os.path.isfile(path):
                    os.remove(path)
                    if name not in deleted:
                        deleted.append(name)  # 原图与缩略图同名，只报告一次
            except OSError as error:
                print(f"清理文件失败 {path}: {error}")
        # 视频预览图命名为 <文件名>.jpg，也要一并清掉
        poster_path = os.path.join(TINY_FOLDER, name + '.jpg')
        try:
            if os.path.isfile(poster_path):
                os.remove(poster_path)
        except OSError as error:
            print(f"清理视频预览图失败 {poster_path}: {error}")
    return deleted


def _safe_equal(a: str, b: str) -> bool:
    """定长时间比较，避免时序侧信道；用 bytes 兼容非 ASCII 密码"""
    return hmac.compare_digest(str(a).encode('utf-8'), str(b).encode('utf-8'))


def verify_admin(admin_name: str, admin_password: str) -> bool:
    """验证管理员账号密码

    密码优先取 .env 里的 ADMIN_PASSWORD（.env 不入库）；
    没有配置时才回退到 managers.json 的旧行为，并在日志里提示风险。
    空密码一律拒绝，避免 managers.json 里留空后被空密码登录。
    """
    if not admin_name or not admin_password:
        return False

    env_user = (settings.ADMIN_USERNAME or 'admin').strip()
    env_password = (settings.ADMIN_PASSWORD or '').strip()
    if env_password:
        return _safe_equal(admin_name, env_user) and _safe_equal(admin_password, env_password)

    # ---- 兼容旧配置：managers.json ----
    if not os.path.exists('managers.json'):
        return False
    try:
        with open('managers.json', 'r', encoding='utf-8') as f:
            managers_data = json.load(f)
    except (OSError, json.JSONDecodeError):
        return False

    legacy_password = (managers_data.get(admin_name) or {}).get('password') or ''
    if not legacy_password:
        return False
    if _safe_equal(admin_password, legacy_password):
        print('[警告] 管理员密码来自 managers.json —— 建议在 backend/.env 里设置 ADMIN_PASSWORD')
        return True
    return False


_manage_file_lock = threading.Lock()
_notice_lock = threading.Lock()
ALL_PERMISSIONS = [
    'view_log', 'notice', 'view_admin_log', 'view_user_log',
    'manage_wall_message', 'manage_polls',
]


def _read_managers() -> dict:
    """读取 managers.json（失败时按空配置处理，不让 500 冒出去）"""
    if not os.path.exists('managers.json'):
        return {}
    try:
        with open('managers.json', 'r', encoding='utf-8') as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError) as error:
        logger.error(f"读取 managers.json 失败: {error}")
        return {}


def get_admin_user_permissions(admin_name: str) -> list:
    """获取管理员权限

    .env 里配置的管理员视为超级管理员：必须**优先**于 managers.json 判断并返回全部权限。
    否则服务器上旧的 managers.json（权限列表还是老版本）会覆盖 env 管理员，
    导致新加的功能权限缺失（例如新上线的「投票管理」直接 403）。
    """
    env_user = (settings.ADMIN_USERNAME or 'admin').strip()
    if settings.ADMIN_PASSWORD and _safe_equal(admin_name, env_user):
        return [{'name': name, 'description': '', 'url': ''} for name in ALL_PERMISSIONS]

    managers_data = _read_managers()
    entry = managers_data.get(admin_name)
    if isinstance(entry, dict) and entry.get('permissions'):
        return entry['permissions']
    return []


def check_permission(permissions: list, name: str) -> bool:
    """检查管理员是否有指定权限"""
    for perm in permissions or []:
        if isinstance(perm, dict) and perm.get('name') == name:
            return True
        if isinstance(perm, str) and perm == name:
            return True
    return False


def _has_permission(admin_user: str, permission: str) -> bool:
    return check_permission(get_admin_user_permissions(admin_user), permission)


def _permission_denied() -> JSONResponse:
    return JSONResponse(status_code=403, content={"success": False, "error": "无权限"})


def get_approved_ids() -> list:
    """获取已审核的消息 ID（去重 + 容错）"""
    if not os.path.exists('manage_message.json'):
        return []
    try:
        with open('manage_message.json', 'r', encoding='utf-8') as f:
            manage_data = json.load(f)
    except (OSError, json.JSONDecodeError) as error:
        logger.error(f"读取 manage_message.json 失败: {error}")
        return []

    entries = (manage_data.get('approved') or {}).get('lg') or []
    result = []
    seen = set()
    for entry in entries:
        try:
            message_id = int(entry.get('id') if isinstance(entry, dict) else entry)
        except (TypeError, ValueError):
            continue
        if message_id in seen:
            continue
        seen.add(message_id)
        result.append(message_id)
    return result


# ==================== 管理员会话 ====================
# 会话方案：把**签名 token** 放在 HttpOnly cookie 里。
# 旧实现把管理员账号和「明文密码」直接写进 cookie，而且前端 localStorage 里还存一份，
# 任何 XSS / 共用电脑 / 浏览器扩展都能直接拿到口令。这里全部废弃。

SESSION_COOKIE_NAME = 'admin_session'
SESSION_MAX_AGE_SECONDS = 7 * 24 * 60 * 60
LEGACY_COOKIE_NAMES = ('admin_user', 'admin_password')


def _session_serializer() -> URLSafeTimedSerializer:
    """签名密钥由 SECRET_KEY + ADMIN_PASSWORD 共同派生

    这样即使 SECRET_KEY 曾经被提交进仓库，只要管理员密码不泄露，token 就无法伪造；
    管理员修改密码后旧会话也会自动失效。
    """
    base = (settings.SECRET_KEY or 'campuswall').encode('utf-8')
    extra = (settings.ADMIN_PASSWORD or 'no-admin-password').encode('utf-8')
    secret = hmac.new(base, extra, hashlib.sha256).hexdigest()
    return URLSafeTimedSerializer(secret, salt='campuswall.admin.session')


def _session_user_allowed(username: str) -> bool:
    """token 里的用户名必须仍对应一个有效管理员"""
    if not username:
        return False
    env_user = (settings.ADMIN_USERNAME or 'admin').strip()
    if settings.ADMIN_PASSWORD:
        return _safe_equal(username, env_user)
    # 兼容旧配置：密码在 managers.json 里时，用户名也必须能在其中找到
    if not os.path.exists('managers.json'):
        return False
    try:
        with open('managers.json', 'r', encoding='utf-8') as f:
            managers_data = json.load(f)
    except (OSError, json.JSONDecodeError):
        return False
    return isinstance(managers_data.get(username), dict)


def _cookie_secure(request: Request) -> bool:
    """HTTPS 环境（含反代）给 cookie 加 Secure；本地 http 调试不加，否则登录不上"""
    forwarded_proto = (request.headers.get('x-forwarded-proto') or '').lower()
    origin = (request.headers.get('origin') or '').lower()
    return (
        request.url.scheme == 'https'
        or forwarded_proto.startswith('https')
        or origin.startswith('https')
    )


def _set_session_cookie(response, request: Request, username: str) -> None:
    token = _session_serializer().dumps({'u': username})
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        max_age=SESSION_MAX_AGE_SECONDS,
        path='/',
        httponly=True,
        samesite='lax',
        secure=_cookie_secure(request),
    )
    # 顺手清掉旧版本的明文凭据 cookie
    for legacy_name in LEGACY_COOKIE_NAMES:
        response.delete_cookie(legacy_name, path='/')


def _clear_session_cookies(response) -> None:
    response.delete_cookie(SESSION_COOKIE_NAME, path='/')
    for legacy_name in LEGACY_COOKIE_NAMES:
        response.delete_cookie(legacy_name, path='/')


def get_admin_username(request: Request) -> Optional[str]:
    """从签名 cookie 里解析已登录管理员；无效/过期返回 None"""
    token = request.cookies.get(SESSION_COOKIE_NAME, '')
    if not token:
        return None
    try:
        payload = _session_serializer().loads(token, max_age=SESSION_MAX_AGE_SECONDS)
    except Exception:
        return None
    username = payload.get('u') if isinstance(payload, dict) else None
    if not isinstance(username, str) or not _session_user_allowed(username):
        return None
    return username


def get_admin_session(request: Request) -> Optional[str]:
    """获取当前登录管理员用户名（未登录返回 None）"""
    return get_admin_username(request)


def _unauthorized() -> JSONResponse:
    return JSONResponse(status_code=401, content={"success": False, "error": "未登录或登录过期"})


@router.get("/verify")
async def verify_admin_login(request: Request):
    """验证管理员登录状态"""
    username = get_admin_username(request)
    if username:
        return JSONResponse(content={"success": True, "username": username})
    return JSONResponse(content={"success": False, "error": "未登录或登录过期"})


# ==================== 登录频率限制（内存实现，不引入额外依赖） ====================
LOGIN_WINDOW_SECONDS = 60   # 统计窗口（秒）
LOGIN_MAX_ATTEMPTS = 10     # 同一 IP 在窗口内允许的登录尝试次数
GLOBAL_MAX_FAILURES = 40    # 全站窗口内允许的失败次数（防止换 IP 分布式爆破）
_login_attempts: Dict[str, List[float]] = {}
_global_failures: List[float] = []


def _client_ip(request: Request) -> str:
    """真实对端 IP。

    默认不信任 X-Forwarded-For（只会在配置了 TRUSTED_PROXIES 时由
    ProxyHeadersMiddleware 改写），否则伪造该请求头就能绕过登录限流。
    """
    return request.client.host if request.client else 'unknown'


def is_login_rate_limited(client_ip: str) -> bool:
    """同一 IP 在窗口内尝试次数超限则返回 True（防爆破）"""
    now = time.time()
    deadline = now - LOGIN_WINDOW_SECONDS
    recent = [t for t in _login_attempts.get(client_ip, []) if t >= deadline]
    if len(recent) >= LOGIN_MAX_ATTEMPTS:
        _login_attempts[client_ip] = recent
        return True
    recent.append(now)
    _login_attempts[client_ip] = recent
    if len(_login_attempts) > 20000:  # 防止内存被大量不同 IP 撑爆
        _login_attempts.clear()
        _login_attempts[client_ip] = recent
    return False


def is_login_globally_locked() -> bool:
    """全站失败次数过多时短暂锁定，避免攻击者换 IP 绕过单 IP 限制"""
    global _global_failures
    now = time.time()
    _global_failures = [t for t in _global_failures if now - t < LOGIN_WINDOW_SECONDS]
    return len(_global_failures) >= GLOBAL_MAX_FAILURES


def record_login_failure():
    _global_failures.append(time.time())


def reset_login_attempts(client_ip: str):
    """登录成功后清空该 IP 的失败计数"""
    _login_attempts.pop(client_ip, None)
    _global_failures.clear()


@router.get("/api/stats")
async def admin_stats(request: Request):
    """后台仪表盘统计：总留言数 / 今日留言数 / 已审核数"""
    admin_user = get_admin_username(request)
    if not admin_user:
        return _unauthorized()

    mm = get_message_manager()
    if mm is None:
        return {"success": False, "error": "消息管理器未初始化"}

    messages = mm.get_all_messages() or []
    today = datetime.now().strftime('%Y-%m-%d')
    return {
        "success": True,
        "total_messages": len(messages),
        "today_messages": sum(1 for m in messages if str(m.get('timestamp', '')).startswith(today)),
        "approved_messages": len(get_approved_ids())
    }


@router.post("/login")
async def admin_login(request: Request):
    """管理员登录处理（带失败频率限制）"""
    client_ip = _client_ip(request)

    # 全站失败兜底：只按 IP 限制时，攻击者换 IP 仍可爆破
    if is_login_globally_locked():
        return JSONResponse(
            status_code=429,
            content={"success": False, "error": f"尝试过于频繁，请 {LOGIN_WINDOW_SECONDS} 秒后再试"}
        )
    if is_login_rate_limited(client_ip):
        return JSONResponse(
            status_code=429,
            content={"success": False, "error": f"尝试过于频繁，请 {LOGIN_WINDOW_SECONDS} 秒后再试"}
        )

    form = await request.form()
    admin_user = str(form.get('username', '')).strip()
    admin_password = str(form.get('password', ''))

    if verify_admin(admin_user, admin_password):
        reset_login_attempts(client_ip)
        logger.info(f"管理员登录成功: {admin_user} (ip={client_ip})")
        response = JSONResponse(content={"success": True, "username": admin_user})
        _set_session_cookie(response, request, admin_user)
        return response

    record_login_failure()
    return JSONResponse(content={"success": False, "error": "用户名或密码错误"})


@router.get("/logout")
async def admin_logout():
    """管理员登出

    返回 JSON 而不是 302：前端用 axios 调用时，跟随重定向会去请求一个并不存在于
    后端的前端路由（/admin/login），在本地开发环境会多出一条 404 噪音。
    """
    response = JSONResponse(content={"success": True})
    _clear_session_cookies(response)
    return response


@router.get("/log")
async def admin_log(request: Request, search: str = ""):
    """查看错误日志（全局异常处理器会写入 error.log）"""
    admin_user = get_admin_username(request)
    if not admin_user:
        return _unauthorized()
    if not _has_permission(admin_user, 'view_log'):
        return _permission_denied()

    log_path = 'error.log'
    if not os.path.exists(log_path):
        return {"log_content": []}
    
    with open(log_path, 'r', encoding='utf-8') as f:
        content = f.readlines()
    
    if len(content) > 1000:
        content = content[-1000:]
    if search:
        content = [line for line in content if search.lower() in line.lower()]
    
    return {"log_content": content, "search_query": search}


@router.get("/admin_log")
async def admin_admin_log(request: Request, search: str = ""):
    """查看管理员日志"""
    admin_user = get_admin_username(request)
    if not admin_user:
        return _unauthorized()
    if not _has_permission(admin_user, 'view_admin_log'):
        return _permission_denied()

    search = (search or '')[:100]

    if not os.path.exists('admin_log.json'):
        return {"log_content": []}
    
    with open('admin_log.json', 'r', encoding='utf-8') as f:
        content = json.load(f)
    
    if len(content) > 1000:
        content = content[-1000:]
    if search:
        content = [line for line in content if search.lower() in line.lower()]
    
    return {"log_content": content, "search_query": search}


@router.post("/delete_message/{message_id}")
async def delete_message(message_id: int, request: Request):
    """删除消息"""
    admin_user = get_admin_username(request)
    if not admin_user:
        return _unauthorized()
    
    permissions = get_admin_user_permissions(admin_user)

    if not check_permission(permissions, "manage_wall_message"):
        return {"success": False, "error": "无权限"}

    mm = get_message_manager()
    if mm is None:
        return {"success": False, "error": "消息管理器未初始化"}
    
    try:
        # 删除前先记下这条留言（含其评论）引用了哪些附件
        target = next((m for m in (mm.get_all_messages() or []) if m.get('id') == message_id), None)
        target_files = collect_files_of_message(target)

        result = mm.delete_message(message_id)
        if result.get('success'):
            # 先把删除落盘，再清理附件；否则进程中断会出现「数据库还有记录、附件已删」
            mm.flush_writes()

        if result.get('success'):
            # 删除后再算还剩哪些引用，只有彻底没人用的文件才清理
            cleaned = delete_unreferenced_files(
                target_files,
                collect_referenced_files(mm, exclude_message_id=message_id)
            )
            result['cleaned_files'] = cleaned

            log_msg = f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}    {admin_user}删除了深高园校园墙的消息 {message_id}"
            if cleaned:
                log_msg += f"，并清理 {len(cleaned)} 个附件"
            log_admin_data(log_msg)

        return result
    except Exception as e:
        return {"success": False, "error": str(e)}


@router.post("/api/delete_comment/{message_id}/{comment_id}")
async def delete_comment(message_id: int, comment_id: str, request: Request):
    """删除评论"""
    admin_user = get_admin_username(request)
    if not admin_user:
        return _unauthorized()
    
    permissions = get_admin_user_permissions(admin_user)
    
    if not check_permission(permissions, "manage_wall_message"):
        return {"success": False, "error": "无权限"}
    
    mm = get_message_manager()
    if mm is None:
        return {"success": False, "error": "消息管理器未初始化"}
    
    try:
        # 删除前先记下这条评论引用了哪些附件
        target_msg = next((m for m in (mm.get_all_messages() or []) if m.get('id') == message_id), None)
        target_comment = None
        if target_msg:
            target_comment = next(
                (c for c in (target_msg.get('comments') or []) if c.get('id') == comment_id), None
            )
        comment_files = [f for f in (target_comment or {}).get('files') or [] if isinstance(f, str) and f]

        result = mm.delete_comment(message_id, comment_id)
        if result.get('success'):
            mm.flush_writes()
            cleaned = delete_unreferenced_files(
                comment_files,
                collect_referenced_files(mm, exclude_message_id=message_id, exclude_comment_id=comment_id)
            )
            result['cleaned_files'] = cleaned

            log_msg = f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}    {admin_user}删除了消息 {message_id} 的评论 {comment_id}"
            if cleaned:
                log_msg += f"，并清理 {len(cleaned)} 个附件"
            log_admin_data(log_msg)
        return result
    except Exception as e:
        return {"success": False, "error": str(e)}


@router.get("/api/messages")
async def admin_get_messages(

    request: Request,
    q: str = "",
    page: int = 1,
    show_all: bool = False
):
    """获取管理消息列表"""
    admin_user = get_admin_username(request)
    if not admin_user:
        return _unauthorized()
    if not _has_permission(admin_user, 'manage_wall_message'):
        return _permission_denied()

    mm = get_message_manager()
    if mm is None:
        return {"messages": [], "total_pages": 0}

    q = (q or '')[:100]
    page = max(1, int(page or 1))
    page_size = 20
    
    likes_list = read_int_list(request, 'likes')
    dislikes_list = read_int_list(request, 'dislikes')
    
    messages = mm.get_messages(like_list=likes_list, dislike_list=dislikes_list, word=q, filter_type='all')
    
    approved_ids = get_approved_ids()
    
    if not show_all:
        messages = [msg for msg in messages if int(msg['id']) not in approved_ids]
    
    total_pages = (len(messages) + page_size - 1) // page_size
    start = (page - 1) * page_size
    end = start + page_size
    paginated_messages = messages[start:end]
    
    return {
        "messages": paginated_messages,
        "total_pages": total_pages
    }


@router.get("/api/get_message/{message_id}")
async def admin_get_message(message_id: int, request: Request):
    """获取单条消息"""
    admin_user = get_admin_username(request)
    if not admin_user:
        return _unauthorized()
    if not _has_permission(admin_user, 'manage_wall_message'):
        return _permission_denied()

    mm = get_message_manager()
    if mm is None:
        return None
    
    likes_list = read_int_list(request, 'likes')
    dislikes_list = read_int_list(request, 'dislikes')
    
    return mm.get_message(message_id, like_list=likes_list, dislike_list=dislikes_list)


@router.get("/api/approved_ids")
async def api_get_approved_ids(request: Request):
    """获取已审核ID列表"""
    admin_user = get_admin_username(request)
    if not admin_user:
        return _unauthorized()
    if not _has_permission(admin_user, 'manage_wall_message'):
        return _permission_denied()
    approved_ids = get_approved_ids()
    return approved_ids


@router.post("/approve_message/{message_id}")
async def approve_message(message_id: int, request: Request):
    """审核 / 取消审核消息

    旧实现"取消审核"只改了局部变量 approved_ids 就 return（从未写回文件），
    所以取消审核永远不生效；追加时也不判重，manage_message.json 里会堆出重复 ID。
    """
    admin_user = get_admin_username(request)
    if not admin_user:
        return _unauthorized()

    permissions = get_admin_user_permissions(admin_user)
    if not check_permission(permissions, "manage_wall_message"):
        return {"success": False, "error": "无权限"}

    try:
        with _manage_file_lock:
            if os.path.exists('manage_message.json'):
                try:
                    with open('manage_message.json', 'r', encoding='utf-8') as f:
                        manage_data = json.load(f)
                except (OSError, json.JSONDecodeError) as error:
                    logger.error(f"读取 manage_message.json 失败，重建: {error}")
                    manage_data = {}
            else:
                manage_data = {}

            if not isinstance(manage_data, dict):
                manage_data = {}
            approved = manage_data.setdefault('approved', {})
            if not isinstance(approved, dict):
                approved = {}
                manage_data['approved'] = approved
            entries = approved.get('lg')
            if not isinstance(entries, list):
                entries = []
                approved['lg'] = entries

            # 规范化：丢掉格式异常/重复的历史条目
            normalized = []
            seen = set()
            for entry in entries:
                try:
                    entry_id = int(entry.get('id') if isinstance(entry, dict) else entry)
                except (TypeError, ValueError):
                    continue
                if entry_id in seen:
                    continue
                seen.add(entry_id)
                normalized.append(entry if isinstance(entry, dict) else {'id': entry_id})
            entries = normalized
            approved['lg'] = entries

            if int(message_id) in seen:
                approved['lg'] = [entry for entry in entries
                                  if int(entry.get('id')) != int(message_id)]
                write_json_atomic('manage_message.json', manage_data)
                return {"success": True, "action": "消息已取消审核"}

            entries.append({
                "id": int(message_id),
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "by": admin_user
            })
            write_json_atomic('manage_message.json', manage_data)
            return {"success": True}
    except Exception as error:
        logger.exception(f"审核消息 {message_id} 失败: {error}")
        return {"success": False, "error": "审核失败"}


@router.post("/notice")
async def notice_post(request: Request):
    """发布公告"""
    admin_user = get_admin_username(request)
    if not admin_user:
        return _unauthorized()
    if not _has_permission(admin_user, 'notice'):
        return _permission_denied()

    form = await request.form()
    notice_content = str(form.get('text', '') or '').strip()
    if not notice_content:
        return {"success": False, "error": "公告内容不能为空"}
    if len(notice_content) > 5000:
        return {"success": False, "error": "公告内容不能超过 5000 字"}

    try:
        with _notice_lock:
            notice_path = os.path.join('static', 'notice.json')
            notices = []
            if os.path.exists(notice_path):
                try:
                    with open(notice_path, 'r', encoding='utf-8') as f:
                        loaded = json.load(f)
                    if isinstance(loaded, list):
                        notices = loaded
                except (OSError, json.JSONDecodeError) as error:
                    logger.error(f"读取 notice.json 失败，重建: {error}")
            notices.append({
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "user": f'管理员{admin_user}',
                "content": notice_content
            })
            write_json_atomic(notice_path, notices)
        # 让刚发布的公告立即出现在首页
        from deps import get_notices
        loader = get_notices()
        if loader is not None:
            loader._load_data()
        return {"success": True}
    except Exception as error:
        logger.exception(f"发布公告失败: {error}")
        return {"success": False, "error": "发布失败"}
