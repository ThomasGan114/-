"""
消息操作路由 - 墙消息相关
"""
import os
from typing import List

from fastapi import APIRouter, Request, Form, File, UploadFile
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from config import get_settings
from cookies import read_int_list, read_payload, write_int_list
from rate_limit import check_rate_limit
import upload_owners
from tools import (
    allowed_file,
    build_stored_filename,
    is_video_file,
    postprocess_uploaded_file,
    save_upload_stream,
    schedule_thumbnail,
    upload_quota_allows,
)
from deps import get_message_manager

settings = get_settings()
router = APIRouter()

# 内容长度/数量限制（旧实现完全不限制，可被刷屏或写入超长正文）
MAX_MESSAGE_TEXT_LENGTH = 5000
MAX_COMMENT_TEXT_LENGTH = 2000
MAX_TAGS = 8
MAX_TAG_LENGTH = 20
MAX_FILES_PER_MESSAGE = 9
MAX_COMMENT_FILES = 9
MAX_REFER_TEXT_LENGTH = 100
MAX_REFER_ID_LENGTH = 64

LIKES_COOKIE = 'likes'
DISLIKES_COOKIE = 'dislikes'


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else 'unknown'


UPLOAD_OWNER_COOKIE = 'upload_owner'
UPLOAD_OWNER_SALT = 'campuswall.upload_owner'
UPLOAD_OWNER_MAX_AGE = 365 * 24 * 60 * 60


def _upload_owner_id(request: Request) -> str:
    """当前设备的上传归属 ID（上传接口会下发签名 cookie）"""
    payload = read_payload(request, UPLOAD_OWNER_COOKIE, UPLOAD_OWNER_SALT, UPLOAD_OWNER_MAX_AGE)
    if isinstance(payload, dict):
        owner = payload.get('id')
        if isinstance(owner, str) and 8 <= len(owner) <= 64:
            return owner
    return ''


def _rate_limited(request: Request, bucket: str, limit: int, window: int, message: str):
    """公共限流检查：超限返回 429 响应，否则返回 None"""
    allowed, retry_after = check_rate_limit(bucket, _client_ip(request), limit, window)
    if allowed:
        return None
    return JSONResponse(
        status_code=429,
        content={'success': False, 'error': f'{message}，请 {retry_after} 秒后再试'},
    )


def _remove_uploaded_files(names: List[str]) -> None:
    """失败回滚：删掉本次已保存的附件（含可能已生成的缩略图/预览图）"""
    tiny_folder = os.path.join('static', 'tiny_files')
    for name in names or []:
        for path in (
            os.path.join(settings.UPLOAD_FOLDER, name),
            os.path.join(tiny_folder, name),
            os.path.join(tiny_folder, name + '.jpg'),
        ):
            try:
                if os.path.isfile(path):
                    os.remove(path)
            except OSError:
                pass


def _parse_tags(raw_tags: str) -> List[str]:
    """解析标签：去空、去重、限数量与长度"""
    tags: List[str] = []
    seen = set()
    for raw in (raw_tags or '').split(','):
        tag = raw.strip()
        if not tag:
            continue
        tag = tag[:MAX_TAG_LENGTH]
        if tag in seen:
            continue
        seen.add(tag)
        tags.append(tag)
        if len(tags) >= MAX_TAGS:
            break
    return tags


def _valid_uploaded_filenames(filenames: List[str]) -> List[str]:
    """只接受确实存在于上传目录里的纯文件名（同样防路径穿越/引用任意文件）"""
    valid: List[str] = []
    seen = set()
    upload_folder = settings.UPLOAD_FOLDER
    for raw in filenames or []:
        name = str(raw or '').strip()
        if not name or os.path.basename(name) != name:
            continue
        if not allowed_file(name):
            continue
        if name in seen:
            continue
        if not os.path.isfile(os.path.join(upload_folder, name)):
            continue
        seen.add(name)
        valid.append(name)
        if len(valid) >= MAX_FILES_PER_MESSAGE:
            break
    return valid


def _needs_thumbnail(filename: str) -> bool:
    """视频的预览图文件名是 <视频名>.jpg，图片缩略图与原名同名"""
    tiny_folder = os.path.join('static', 'tiny_files')
    if is_video_file(filename):
        return not os.path.exists(os.path.join(tiny_folder, filename + '.jpg'))
    return not os.path.exists(os.path.join(tiny_folder, filename))


@router.post("/comment/{message_id}")
async def comment_message(
    message_id: int,
    request: Request,
    text: str = Form(default=""),
    refer: str = Form(default=""),
    refer_id: str = Form(default=""),
    file: List[UploadFile] = File(default=[])
):
    """评论消息"""
    text = (text or '').strip()
    if not text:
        return {"success": False, "error": "输入不能为空"}
    if len(text) > MAX_COMMENT_TEXT_LENGTH:
        return {"success": False, "error": f"评论不能超过 {MAX_COMMENT_TEXT_LENGTH} 字"}
    if len(file) > MAX_COMMENT_FILES:
        return {"success": False, "error": f"一条评论最多 {MAX_COMMENT_FILES} 个附件"}

    # 楼中楼回复：refer 仅作展示（如「回复 12楼」），refer_id 指向被回复的评论
    refer = str(refer or '').strip()[:MAX_REFER_TEXT_LENGTH]
    refer_id = str(refer_id or '').strip()[:MAX_REFER_ID_LENGTH]

    mm = get_message_manager()
    if mm is None:
        return {"success": False, "error": "消息管理器未初始化"}

    if not mm.is_message_exist(message_id):
        return {"success": False, "error": "留言不存在。"}

    # refer_id 必须真的指向这条留言下的某条评论，避免客户端塞任意字符串
    if refer_id:
        comment_ids = {c.get('id') for c in (mm.get_message(message_id) or {}).get('comments') or [] if isinstance(c, dict)}
        if refer_id not in comment_ids:
            refer_id = ''
            refer = ''

    limited = _rate_limited(
        request, 'wall-comment',
        settings.COMMENT_RATE_LIMIT, settings.COMMENT_RATE_WINDOW, '评论太频繁',
    )
    if limited is not None:
        return limited

    client_ip = _client_ip(request)
    if not upload_quota_allows(client_ip, 0):
        return {"success": False, "error": "今天的上传量已达上限，请明天再试"}

    result_files = []
    total_uploaded = 0

    def _fail(message: str):
        # 评论没有创建成功时，把本次已保存的附件一起回滚，避免留下孤儿文件
        _remove_uploaded_files(result_files)
        return {"success": False, "error": message}

    for uploaded_file in file:
        if not uploaded_file or not uploaded_file.filename:
            continue
        if not allowed_file(uploaded_file.filename):
            return _fail("文件格式不支持或文件为空。")

        # 落盘名由服务端生成（扩展名白名单），不直接使用客户端文件名
        try:
            stored_name = build_stored_filename(uploaded_file.filename)
        except ValueError:
            return _fail("文件格式不支持或文件为空。")

        file_path = os.path.join(settings.UPLOAD_FOLDER, stored_name)
        try:
            saved_bytes = await save_upload_stream(
                uploaded_file, file_path, settings.COMMENT_UPLOAD_MAX_BYTES
            )
        except ValueError:
            return _fail("单个附件过大。")

        total_uploaded += saved_bytes
        if total_uploaded > settings.COMMENT_UPLOAD_TOTAL_BYTES:
            _remove_uploaded_files([stored_name])
            return _fail("附件总大小超限。")

        if not upload_quota_allows(client_ip, saved_bytes):
            _remove_uploaded_files([stored_name])
            return _fail("今天的上传量已达上限，请明天再试")

        # 真正转码/生成缩略图（旧实现只把 .mov 改名成 .mp4，浏览器放不出来）
        filename = await run_in_threadpool(postprocess_uploaded_file, stored_name)
        result_files.append(filename)

    result = mm.comment_message(id=message_id, text=text, files=result_files, refer=refer, refer_id=refer_id)
    if not result.get('success'):
        _remove_uploaded_files(result_files)
    else:
        mm.flush_writes()
    return result


@router.post("/like/{message_id}")
async def like_message(message_id: int, request: Request):
    """点赞消息（是否已赞由**签名 cookie** 决定，客户端无法伪造/清零）"""
    mm = get_message_manager()
    if mm is None:
        return {"success": False, "error": "消息管理器未初始化"}

    limited = _rate_limited(
        request, 'wall-like',
        settings.LIKE_RATE_LIMIT, settings.LIKE_RATE_WINDOW, '操作太频繁',
    )
    if limited is not None:
        return limited

    liked_ids = read_int_list(request, LIKES_COOKIE)
    result = mm.like_message(id=message_id, like_list=liked_ids)

    if not result.get('success'):
        return result

    response = JSONResponse(content=result)
    action = result.get('action')
    if action == 'like':
        next_ids = liked_ids + [message_id]
    elif action == 'cancel':
        next_ids = [item for item in liked_ids if item != message_id]
    else:
        next_ids = liked_ids
    write_int_list(response, request, LIKES_COOKIE, next_ids)
    return response


@router.post("/dislike/{message_id}")
async def dislike_message(message_id: int, request: Request):
    """点踩消息"""
    mm = get_message_manager()
    if mm is None:
        return {"success": False, "error": "消息管理器未初始化"}

    limited = _rate_limited(
        request, 'wall-dislike',
        settings.LIKE_RATE_LIMIT, settings.LIKE_RATE_WINDOW, '操作太频繁',
    )
    if limited is not None:
        return limited

    disliked_ids = read_int_list(request, DISLIKES_COOKIE)
    result = mm.dislike_message(id=message_id, dislike_list=disliked_ids)

    if not result.get('success'):
        return result

    response = JSONResponse(content=result)
    action = result.get('action')
    if action == 'dislike':
        next_ids = disliked_ids + [message_id]
    elif action == 'cancel':
        next_ids = [item for item in disliked_ids if item != message_id]
    else:
        next_ids = disliked_ids
    write_int_list(response, request, DISLIKES_COOKIE, next_ids)
    return response


@router.post("/submit")
async def wall_submit(
    request: Request,
    text: str = Form(default=""),
    filenames: List[str] = Form(default=[]),
    tags: str = Form(default="")
):
    """提交新消息"""
    limited = _rate_limited(
        request, 'wall-submit',
        settings.WALL_SUBMIT_RATE_LIMIT, settings.WALL_SUBMIT_RATE_WINDOW, '发布太频繁',
    )
    if limited is not None:
        return limited

    mm = get_message_manager()
    if mm is None:
        return {"success": False, "error": "消息管理器未初始化"}

    text = (text or '').strip()
    if len(text) > MAX_MESSAGE_TEXT_LENGTH:
        return {"success": False, "error": f"留言不能超过 {MAX_MESSAGE_TEXT_LENGTH} 字"}

    valid_files = _valid_uploaded_filenames(filenames)
    # 只允许引用「自己上传」「没有归属记录的旧文件」；别人的文件直接过滤掉
    allowed_files, rejected_files = upload_owners.filter_allowed_by_owner(
        valid_files, _upload_owner_id(request)
    )
    if rejected_files:
        # 明确报错而不是静默丢附件：避免用户以为图片发出去了、实际没发
        return {"success": False, "error": "附件无效或不属于当前设备，请重新上传"}
    valid_files = allowed_files
    if not text and not valid_files:
        return {"success": False, "error": "输入不能为空"}

    tag_list = _parse_tags(tags)

    mm.post_message(text=text, files=valid_files, tags=tag_list)
    # 用户可见的写操作：等落盘后再返回，避免刚发布完进程重启导致丢留言
    mm.flush_writes()

    owner_id = _upload_owner_id(request)
    if owner_id and valid_files:
        try:
            upload_owners.record_owners(valid_files, owner_id)
        except Exception:  # noqa: BLE001 - 归属记录失败不影响发布
            pass

    # 缺缩略图的补生成（视频看 <文件名>.jpg）
    for filename in valid_files:
        if _needs_thumbnail(filename):
            schedule_thumbnail([filename])

    return {"success": True}
