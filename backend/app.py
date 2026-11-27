import os
import json
import re
import time
import shutil
import uuid
import logging
import threading
import traceback
from logging.handlers import RotatingFileHandler
from datetime import datetime
from typing import List, Optional, Dict

from fastapi import FastAPI, Request, Form, File, UploadFile, HTTPException, Response
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from starlette.concurrency import run_in_threadpool
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware
from contextlib import asynccontextmanager

from config import get_settings, Config
from msg import init_message_manager
from tools import (
    FileLoader,
    allowed_file,
    append_error_log,
    build_stored_filename,
    cleanup_stale_chunk_dirs,
    is_valid_file_key,
    postprocess_uploaded_file,
    save_upload_stream,
    upload_quota_allows,
)
from cookies import read_payload, write_payload
import upload_owners
from mail import MailSender
from deps import set_message_manager, set_notices

# 配置
settings = get_settings()
config = Config().config

# 全局变量（仅在本模块使用，通过 deps 模块共享）
MessageManager = None
Notices = None
EmailSender = None
db = None

# ==================== 上传限制 ====================

CHUNK_UPLOAD_MAX_BYTES = int(config['CHUNK_UPLOAD_MAX_BYTES'])
FILE_UPLOAD_MAX_BYTES = int(config['FILE_UPLOAD_MAX_BYTES'])
DIRECT_UPLOAD_MAX_BYTES = int(config['DIRECT_UPLOAD_MAX_BYTES'])
COMMENT_UPLOAD_TOTAL_BYTES = int(config['COMMENT_UPLOAD_TOTAL_BYTES'])
MAX_CHUNKS = 200  # 100MB / 5MB = 20 片，留足余量


def _client_ip(request: Request) -> str:
    """真实客户端 IP

    注意：默认**不信任** X-Forwarded-For（只有显式配置 TRUSTED_PROXIES 时才使用
    ProxyHeadersMiddleware），否则攻击者伪造请求头就能绕过登录/上传/投票限流。
    """
    return request.client.host if request.client else 'unknown'


def _error(message: str, status_code: int = 200) -> JSONResponse:
    return JSONResponse(status_code=status_code, content={'success': False, 'error': message})


# ==================== 上传归属设备（签名 cookie） ====================

UPLOAD_OWNER_COOKIE = 'upload_owner'
UPLOAD_OWNER_SALT = 'campuswall.upload_owner'
UPLOAD_OWNER_MAX_AGE = 365 * 24 * 60 * 60


def _get_upload_owner(request: Request) -> Optional[str]:
    """读取服务端签名的上传设备标识；缺失/被篡改返回 None"""
    payload = read_payload(request, UPLOAD_OWNER_COOKIE, UPLOAD_OWNER_SALT, UPLOAD_OWNER_MAX_AGE)
    if isinstance(payload, dict):
        owner = payload.get('id')
        if isinstance(owner, str) and 8 <= len(owner) <= 64:
            return owner
    return None


def _ensure_upload_owner(request: Request, response: Response) -> str:
    """确保当前浏览器拥有上传设备标识，并写入响应 cookie"""
    owner = _get_upload_owner(request)
    if owner:
        return owner
    owner = uuid.uuid4().hex
    write_payload(
        response, request, UPLOAD_OWNER_COOKIE, {'id': owner},
        UPLOAD_OWNER_SALT, UPLOAD_OWNER_MAX_AGE,
    )
    return owner


def setup_logging():
    """设置日志（按大小轮转，避免 info.log 无限增长）"""
    if not os.path.exists('logs'):
        os.makedirs('logs')

    max_bytes = int(config.get('LOG_MAX_BYTES') or 5 * 1024 * 1024)
    backup_count = int(config.get('LOG_BACKUP_COUNT') or 3)
    logging.basicConfig(
        level=logging.INFO,
        format='[%(asctime)s] %(levelname)s: %(message)s',
        handlers=[
            RotatingFileHandler(
                'logs/info.log',
                maxBytes=max_bytes,
                backupCount=backup_count,
                encoding='utf-8',
            ),
            logging.StreamHandler()
        ]
    )
    return logging.getLogger(__name__)


logger = setup_logging()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    global MessageManager, Notices, EmailSender, db

    logger.info("正在初始化应用...")

    # 初始化消息管理器（内部会做旧库迁移：static/messages -> data/messages）
    MessageManager = init_message_manager(config['lg_messages_path'])
    set_message_manager(MessageManager)

    # 初始化公告加载器
    notice_path = os.path.join('static', 'notice.json')
    Notices = FileLoader(notice_path)
    set_notices(Notices)

    # 初始化邮件发送器
    if config.get('smtp_server'):
        EmailSender = MailSender(
            config['smtp_server'],
            config.get('smtp_port', 465),
            config.get('sender_email', ''),
            config.get('email_sender_password', '')
        )

    # 确保必要的目录存在
    os.makedirs(config['UPLOAD_FOLDER'], exist_ok=True)
    os.makedirs(config['CHUNK_FOLDER'], exist_ok=True)
    os.makedirs(config['AVATAR_FOLDER'], exist_ok=True)
    os.makedirs(os.path.join('static', 'tiny_files'), exist_ok=True)

    # 清理失败/放弃的分片上传残留
    removed = cleanup_stale_chunk_dirs(config['CHUNK_FOLDER'], max_age_hours=24)
    if removed:
        logger.info(f"已清理 {removed} 个过期分片目录")

    # 孤儿上传文件自动清理：启动时先跑一次，之后按间隔循环
    _start_orphan_cleanup(MessageManager)

    logger.info("应用初始化完成")

    yield

    logger.info("正在关闭应用...")
    # 停机前把在途写库任务落盘，避免丢最近的操作
    if MessageManager is not None:
        try:
            MessageManager.shutdown()
        except Exception as error:  # noqa: BLE001
            logger.warning(f"关闭消息管理器失败: {error}")


# 创建 FastAPI 应用
# /docs、/redoc 默认关闭（生产不必暴露接口文档）；需要时在 .env 里设 ENABLE_API_DOCS=True
_docs_enabled = bool(config.get('ENABLE_API_DOCS'))
app = FastAPI(
    title="深高园校园墙 API",
    description="深高园校园墙后端服务 - FastAPI 版本",
    version="2.0.0",
    lifespan=lifespan,
    docs_url='/docs' if _docs_enabled else None,
    redoc_url='/redoc' if _docs_enabled else None,
    openapi_url='/openapi.json' if _docs_enabled else None,
)

# ==================== 中间件 ====================
# 说明：Starlette 中「最后注册的中间件最外层」。注册顺序见下方代码块末尾。

# CORS 配置 - 允许携带凭证的跨域请求
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "Content-Disposition", "Accept", "Origin", "X-Requested-With"],
    expose_headers=["Set-Cookie", "Content-Type", "Access-Control-Allow-Origin", "Access-Control-Allow-Credentials"],
    max_age=3600,
)

# 只有显式配置了受信任代理时才解析 X-Forwarded-For。
# 留空时 request.client.host 就是真实 TCP 对端，客户端无法伪造 IP 绕过限流。
_trusted_proxies = [item.strip() for item in (settings.TRUSTED_PROXIES or '').split(',') if item.strip()]
if _trusted_proxies:
    app.add_middleware(ProxyHeadersMiddleware, trusted_hosts=_trusted_proxies)


# 反代后面的跳转修正：FastAPI 的 307（如补末尾斜杠）会生成绝对地址，
# 而经过 Netlify 反向代理后后端看到的 Host 是内网/裸 IP，浏览器会拿到
# http://193.112.17.150:5412/...，在 HTTPS 页面上被当作混合内容直接拦截。
# 这里统一把绝对跳转改写成相对路径，交给当前域名处理。
@app.middleware("http")
async def keep_redirects_relative(request: Request, call_next):
    response = await call_next(request)
    location = response.headers.get("location")
    if location and location.startswith(("http://", "https://")):
        from urllib.parse import urlsplit
        parts = urlsplit(location)
        if parts.path:
            response.headers["location"] = parts.path + (f"?{parts.query}" if parts.query else "")
    return response


@app.middleware("http")
async def security_headers(request: Request, call_next):
    """给所有响应补基础安全头"""
    response = await call_next(request)
    response.headers.setdefault('X-Content-Type-Options', 'nosniff')
    response.headers.setdefault('Referrer-Policy', 'strict-origin-when-cross-origin')
    response.headers.setdefault('X-Frame-Options', 'DENY')
    response.headers.setdefault('X-Permitted-Cross-Domain-Policies', 'none')
    response.headers.setdefault(
        'Permissions-Policy', 'camera=(), geolocation=(), microphone=(self)'
    )

    path = request.url.path or ''
    # 接口（尤其后台/登录/投票）响应禁止被浏览器或 CDN 缓存
    if path.startswith('/api/'):
        response.headers['Cache-Control'] = 'no-store'

    # 只有 HTTPS（含反代转发头）才发 HSTS；本地 HTTP 调试发了也没用
    forwarded_proto = (request.headers.get('x-forwarded-proto') or '').lower()
    if request.url.scheme == 'https' or forwarded_proto.startswith('https'):
        response.headers.setdefault('Strict-Transport-Security', 'max-age=31536000')

    return response


# 请求体大小限制（必须在解析 multipart 之前拦下来，否则大文件会先被写进临时文件）
_UPLOAD_PATH_LIMITS = (
    ('/api/chunked_upload', CHUNK_UPLOAD_MAX_BYTES + 2 * 1024 * 1024),
    ('/api/direct_upload', DIRECT_UPLOAD_MAX_BYTES + 2 * 1024 * 1024),
    ('/api/wall/comment', COMMENT_UPLOAD_TOTAL_BYTES + 2 * 1024 * 1024),
)
_GENERAL_API_MAX_BYTES = 20 * 1024 * 1024


def _request_body_limit(path: str) -> int:
    for prefix, limit in _UPLOAD_PATH_LIMITS:
        if path.startswith(prefix):
            return limit
    if path.startswith('/api/'):
        return _GENERAL_API_MAX_BYTES
    return 2 * 1024 * 1024


@app.middleware("http")
async def limit_request_body(request: Request, call_next):
    raw_length = request.headers.get('content-length')
    if raw_length:
        try:
            length = int(raw_length)
        except ValueError:
            length = None
        if length is not None and length > _request_body_limit(request.url.path):
            return JSONResponse(status_code=413, content={'success': False, 'error': '内容过大'})
    return await call_next(request)


# ==================== 孤儿上传文件清理 ====================

def _collect_referenced_files(mm) -> set:
    referenced = set()
    for message in (mm.get_all_messages() or []):
        if not isinstance(message, dict):
            continue
        for name in (message.get('files') or []):
            if isinstance(name, str) and name:
                referenced.add(name)
        for comment in (message.get('comments') or []):
            if isinstance(comment, dict):
                for name in (comment.get('files') or []):
                    if isinstance(name, str) and name:
                        referenced.add(name)
    return referenced


def cleanup_orphan_files(mm) -> int:
    """删除「没有被任何留言/评论引用」且超过保留期的上传文件与缩略图

    只删 mtime 早于保留期的文件，正在上传/刚上传的文件不会被误删。
    """
    if mm is None:
        return 0
    keep_days = int(config.get('ORPHAN_CLEANUP_DAYS') or 7)
    deadline = time.time() - keep_days * 24 * 60 * 60
    referenced = _collect_referenced_files(mm)

    folders = [
        (config['UPLOAD_FOLDER'], False),
        (os.path.join('static', 'tiny_files'), True),
    ]
    removed = 0
    existing_uploads = set()
    for folder, is_tiny in folders:
        if not os.path.isdir(folder):
            continue
        try:
            names = os.listdir(folder)
        except OSError:
            continue
        for name in names:
            if name.startswith('.'):
                continue
            path = os.path.join(folder, name)
            if not os.path.isfile(path):
                continue
            if not is_tiny:
                existing_uploads.add(name)
            # 视频预览图是 <原文件名>.jpg
            referenced_name = name[:-4] if (is_tiny and name.endswith('.jpg')) else name
            if name in referenced or referenced_name in referenced:
                continue
            try:
                if os.path.getmtime(path) >= deadline:
                    continue
                os.remove(path)
                removed += 1
            except OSError:
                continue

    try:
        upload_owners.prune(keep_days, existing_files=existing_uploads)
    except Exception as error:  # noqa: BLE001
        logger.warning(f"清理上传归属记录失败: {error}")

    return removed


def _start_orphan_cleanup(mm) -> None:
    if mm is None:
        return
    interval_hours = int(config.get('ORPHAN_CLEANUP_INTERVAL_HOURS') or 24)
    interval_seconds = max(3600, interval_hours * 3600)

    def _loop():
        while True:
            try:
                removed = cleanup_orphan_files(mm)
                if removed:
                    logger.info(f"已清理 {removed} 个孤儿上传文件")
            except Exception as error:  # noqa: BLE001
                logger.warning(f"清理孤儿上传文件失败: {error}")
            time.sleep(interval_seconds)

    threading.Thread(target=_loop, name='orphan-cleanup', daemon=True).start()


# ==================== 静态文件 ====================
# 注意：**不要**把整个 static/ 目录挂出去 —— 里面曾经同时放着留言数据库
# static/messages/messages.db，等于把整库挂在公网（/static/messages/messages.db 可下载）。
# 这里只挂载确实需要公开的三个子目录。


class CachedStaticFiles(StaticFiles):
    """给公开静态资源加长缓存

    文件名都是 uuid 开头的不可变文件，可以放心长缓存；
    否则每张图片每次刷新都要经 Netlify 反代回源到腾讯云（手机端一屏十几张图）。
    """

    def __init__(self, directory: str, max_age: int = 86400, cdn_max_age: int = 3600, **kwargs):
        super().__init__(directory=directory, **kwargs)
        self.max_age = max_age
        self.cdn_max_age = cdn_max_age

    async def get_response(self, path, scope):
        response = await super().get_response(path, scope)
        if response.status_code == 200:
            # 文件是 uuid 命名的不可变文件，可以缓存；但删除留言后 CDN 仍可能命中旧缓存，
            # 所以 TTL 不宜过长（旧实现是 30 天 immutable）。
            response.headers.setdefault('Cache-Control', f'public, max-age={self.max_age}')
            if self.cdn_max_age > 0:
                response.headers.setdefault(
                    'Netlify-CDN-Cache-Control', f'public, max-age={self.cdn_max_age}'
                )
        return response


_upload_cache_max_age = int(config.get('UPLOAD_CACHE_MAX_AGE') or 86400)
_upload_cdn_cache_max_age = int(config.get('UPLOAD_CDN_CACHE_MAX_AGE') or 3600)
for _public_dir in ('uploads', 'tiny_files', 'avatars'):
    os.makedirs(os.path.join('static', _public_dir), exist_ok=True)
    app.mount(
        f'/static/{_public_dir}',
        CachedStaticFiles(
            directory=os.path.join('static', _public_dir),
            max_age=_upload_cache_max_age,
            cdn_max_age=_upload_cdn_cache_max_age,
        ),
        name=f'static-{_public_dir}',
    )


# ==================== 导入路由 ====================
from routes import router as main_router
app.include_router(main_router)


# ==================== 文件上传相关路由 ====================

@app.get("/health")
async def health():
    """健康检查"""
    return {"status": "ok"}


@app.post("/api/chunked_upload")
async def chunked_upload(
    request: Request,
    response: Response,
    chunk: UploadFile = File(...),
    chunkIndex: int = Form(...),
    totalChunks: int = Form(...),
    fileKey: str = Form(...),
    originalName: str = Form(...)
):
    """分片上传

    安全性说明（此前几个都是真实漏洞）：
      · fileKey 会被当目录名使用，必须校验字符集，否则 ../../../x 可以穿越到任意目录
      · 分片落盘名完全由服务端生成（<index>.chunk），不使用客户端 chunk.filename
      · 单个分片限制体积，超限直接拒绝
    """
    try:
        # 第一次上传时下发签名的「上传设备」cookie，用于后续把文件绑定到这台设备
        _ensure_upload_owner(request, response)

        if not is_valid_file_key(fileKey):
            return _error("分片标识不合法")
        if totalChunks < 1 or totalChunks > MAX_CHUNKS:
            return _error("分片数量不合法")
        if chunkIndex < 0 or chunkIndex >= totalChunks:
            return _error("分片序号不合法")
        if not originalName or not allowed_file(originalName):
            return _error("文件格式不允许")

        client_ip = _client_ip(request)
        if not upload_quota_allows(client_ip, 0):
            return _error("今天的上传量已达上限，请明天再试", status_code=429)

        file_dir = os.path.join(config['CHUNK_FOLDER'], fileKey)
        os.makedirs(file_dir, exist_ok=True)
        # 顺手清理长时间无人认领的分片目录（每小时最多一次）
        _maybe_cleanup_chunks()

        chunk_path = os.path.join(file_dir, f'{chunkIndex:05d}.chunk')
        saved_bytes = await save_upload_stream(chunk, chunk_path, CHUNK_UPLOAD_MAX_BYTES)
        if not upload_quota_allows(client_ip, saved_bytes):
            try:
                os.remove(chunk_path)
            except OSError:
                pass
            return _error("今天的上传量已达上限，请明天再试", status_code=429)

        # 记录元数据（评分片覆盖写，内容以最后一次为准）
        metadata_path = os.path.join(file_dir, 'metadata.json')
        with open(metadata_path, 'w', encoding='utf-8') as metadata_file:
            json.dump({
                'original_name': os.path.basename(str(originalName)),
                'total_chunks': int(totalChunks),
                'timestamp': time.time(),
            }, metadata_file)

        uploaded_chunks = len([
            name for name in os.listdir(file_dir) if re.fullmatch(r'\d{5}\.chunk', name)
        ])
        return {
            "success": True,
            "uploadedChunks": uploaded_chunks,
            "totalChunks": totalChunks,
        }
    except ValueError as error:
        return _error(str(error), status_code=413)
    except Exception as error:
        logger.exception(f"分片上传失败: {error}")
        return _error("分片上传失败")


_last_chunk_cleanup = 0.0


def _maybe_cleanup_chunks():
    """限频清理过期分片目录"""
    global _last_chunk_cleanup
    now = time.time()
    if now - _last_chunk_cleanup < 3600:
        return
    _last_chunk_cleanup = now
    try:
        cleanup_stale_chunk_dirs(config['CHUNK_FOLDER'], max_age_hours=24)
    except Exception as error:
        logger.warning(f"清理分片目录失败: {error}")


@app.post("/api/merge_chunks")
async def merge_chunks(request: Request, response: Response):
    """合并分片

    安全点：合并后的文件名扩展名必须来自白名单（旧实现允许 originalName 里带
    .html/.svg，文件以可执行 HTML 落到公开静态目录，构成同源存储型 XSS）。
    """
    try:
        try:
            data = await request.json()
        except Exception:
            return _error("请求格式错误")
        if not isinstance(data, dict):
            return _error("请求格式错误")

        owner_id = _ensure_upload_owner(request, response)

        file_key = str(data.get('fileKey') or '')
        if not is_valid_file_key(file_key):
            return _error("分片标识不合法")

        chunk_dir = os.path.join(config['CHUNK_FOLDER'], file_key)
        metadata_path = os.path.join(chunk_dir, 'metadata.json')
        if not os.path.isdir(chunk_dir) or not os.path.isfile(metadata_path):
            return _error("分片目录不存在")

        try:
            with open(metadata_path, 'r', encoding='utf-8') as metadata_file:
                metadata = json.load(metadata_file)
        except (OSError, json.JSONDecodeError):
            return _error("分片元数据损坏")

        try:
            stored_name = build_stored_filename(metadata.get('original_name') or '')
        except ValueError:
            return _error("文件格式不允许")

        expected_chunks = int(metadata.get('total_chunks') or 0)
        if expected_chunks < 1 or expected_chunks > MAX_CHUNKS:
            return _error("分片数量不合法")

        chunk_files = sorted(
            [name for name in os.listdir(chunk_dir) if re.fullmatch(r'\d{5}\.chunk', name)],
            key=lambda name: int(name[:5])
        )
        indices = [int(name[:5]) for name in chunk_files]
        if len(chunk_files) != expected_chunks or indices != list(range(expected_chunks)):
            return _error("分片不完整，请重新上传")

        total_size = sum(
            os.path.getsize(os.path.join(chunk_dir, name)) for name in chunk_files
        )
        if total_size > FILE_UPLOAD_MAX_BYTES:
            return _error("文件过大")

        upload_path = os.path.join(config['UPLOAD_FOLDER'], stored_name)
        temp_path = os.path.join(config['UPLOAD_FOLDER'], f'.merge_{uuid.uuid4().hex}.part')
        try:
            with open(temp_path, 'wb') as output_file:
                for chunk_name in chunk_files:
                    with open(os.path.join(chunk_dir, chunk_name), 'rb') as input_file:
                        shutil.copyfileobj(input_file, output_file)
            os.replace(temp_path, upload_path)
        except Exception:
            try:
                os.remove(temp_path)
            except OSError:
                pass
            raise

        # 图片转码 / 视频 faststart 会阻塞一段时间，放到线程池里执行
        filename = await run_in_threadpool(postprocess_uploaded_file, stored_name)
        # 记录文件归属，提交留言时只允许引用自己上传的文件
        try:
            upload_owners.record_owners([filename], owner_id)
        except Exception as error:  # noqa: BLE001 - 归属记录失败不应让上传失败
            logger.warning(f"记录上传归属失败 {filename}: {error}")

        # 清理分片目录
        try:
            for chunk_name in chunk_files:
                os.remove(os.path.join(chunk_dir, chunk_name))
            os.remove(metadata_path)
            os.rmdir(chunk_dir)
        except OSError as error:
            logger.warning(f"清理分片目录失败 {chunk_dir}: {error}")

        return {"success": True, "filenames": [filename]}
    except Exception as error:
        logger.exception(f"合并文件失败: {error}")
        return _error("合并文件失败")


@app.post("/api/direct_upload")
async def direct_upload(
    request: Request,
    response: Response,
    file: UploadFile = File(...),
    originalName: str = Form(default="")
):
    """直接上传文件（小文件）

    安全点：落盘名由 build_stored_filename 生成，扩展名必须在白名单内；
    客户端传的 originalName 只用于展示，不能决定文件类型。
    """
    try:
        owner_id = _ensure_upload_owner(request, response)

        candidate_name = (originalName or file.filename or '').strip()
        try:
            stored_name = build_stored_filename(candidate_name)
        except ValueError:
            return _error("文件类型不支持")

        client_ip = _client_ip(request)
        if not upload_quota_allows(client_ip, 0):
            return _error("今天的上传量已达上限，请明天再试", status_code=429)

        file_path = os.path.join(config['UPLOAD_FOLDER'], stored_name)
        saved_bytes = await save_upload_stream(file, file_path, DIRECT_UPLOAD_MAX_BYTES)
        if not upload_quota_allows(client_ip, saved_bytes):
            try:
                os.remove(file_path)
            except OSError:
                pass
            return _error("今天的上传量已达上限，请明天再试", status_code=429)

        filename = await run_in_threadpool(postprocess_uploaded_file, stored_name)
        try:
            upload_owners.record_owners([filename], owner_id)
        except Exception as error:  # noqa: BLE001
            logger.warning(f"记录上传归属失败 {filename}: {error}")
        return {"success": True, "filenames": [filename]}
    except ValueError as error:
        return _error(str(error), status_code=413)
    except Exception as error:
        logger.exception(f"直接上传失败: {error}")
        return _error("文件上传失败")


# ==================== 错误处理 ====================

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """全局异常处理：写业务日志 + error.log（后台错误日志页面可查看）"""
    logger.exception(f"未处理的异常: {exc}")
    try:
        trace = traceback.format_exc()
        append_error_log(
            f"{request.method} {request.url.path} -> {type(exc).__name__}: {exc}\n{trace[:4000]}"
        )
    except Exception:  # noqa: BLE001 - 记录错误日志本身失败时忽略
        pass
    return JSONResponse(
        status_code=500,
        content={"success": False, "error": "服务器内部错误"}
    )


# ==================== 主程序入口 ====================

if __name__ == '__main__':
    import uvicorn

    uvicorn.run(
        "app:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
        workers=1
    )
