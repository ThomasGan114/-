"""
API 路由 - 静态文件和消息相关
"""
from fastapi import APIRouter, Request, Query

from config import get_settings
from cookies import read_int_list
from deps import get_message_manager, get_notices

settings = get_settings()
router = APIRouter()

# 单次最多返回多少条：旧实现 end 由客户端随意指定（比如一次拉 1000 条）
MAX_PAGE_SIZE = 50
MAX_SEARCH_LENGTH = 100

VALID_SORTS = {'newest', 'likes', 'dislikes'}
VALID_FILTERS = {'all', 'files'}


def _approved_id_set():
    """当前已审核的消息 ID 集合（延迟导入避免路由模块循环依赖）"""
    try:
        from .admin import get_approved_ids
        return {int(item) for item in get_approved_ids()}
    except Exception:  # noqa: BLE001 - 审核记录读不到时按「不过滤」处理
        return set()


def _filter_approved(messages):
    """审核门禁开启时，公开接口只返回管理员审核过的消息"""
    if not settings.ENFORCE_APPROVAL:
        return messages
    approved = _approved_id_set()
    return [message for message in messages if int(message.get('id')) in approved]


def _is_approved(message_id: int) -> bool:
    if not settings.ENFORCE_APPROVAL:
        return True
    return int(message_id) in _approved_id_set()


def _liked_ids(request: Request):
    return read_int_list(request, 'likes')


def _disliked_ids(request: Request):
    return read_int_list(request, 'dislikes')


@router.get("/get_messages")
async def get_messages(
    request: Request,
    s: str = Query(default="newest", description="排序方式"),
    w: str = Query(default="", description="搜索关键词"),
    f: str = Query(default="all", description="过滤条件"),
    start: int = Query(default=0, ge=0),
    end: int = Query(default=10, ge=1)
):
    """获取消息列表（分页参数做了上限收敛）"""
    mm = get_message_manager()
    if mm is None:
        return {"data": [], "total": 0}

    start = max(0, int(start))
    end = max(start + 1, int(end))
    if end - start > MAX_PAGE_SIZE:
        end = start + MAX_PAGE_SIZE

    sort = s if s in VALID_SORTS else 'newest'
    filter_type = f if f in VALID_FILTERS else 'all'
    word = (w or '')[:MAX_SEARCH_LENGTH]

    like_list = _liked_ids(request)
    dislike_list = _disliked_ids(request)

    if settings.ENFORCE_APPROVAL:
        # 审核门禁开启：需要先按审核状态过滤，再分页
        messages = _filter_approved(mm.get_messages(
            like_list=like_list,
            dislike_list=dislike_list,
            sort=sort,
            word=word,
            filter_type=filter_type
        ))
        return {
            "data": messages[start:end],
            "total": len(messages),
        }

    # 未开启审核：只复制当前页的留言，避免每次请求都复制全部数据
    page_messages, total = mm.get_messages_page(
        like_list=like_list,
        dislike_list=dislike_list,
        sort=sort,
        word=word,
        filter_type=filter_type,
        start=start,
        end=end,
    )
    return {
        "data": page_messages,
        "total": total,
    }


@router.post("/notice")
async def get_notice():
    """获取公告"""
    notices = get_notices()
    return {"success": True, "content": notices.data if notices else []}


@router.get("/get_page_size")
async def get_page_size():
    """获取每页大小"""
    return {"page_size": settings.MESSAGE_PAGE_SIZE}


@router.post("/get_message_details/{message_id}")
async def get_message_details(request: Request, message_id: int):
    """获取消息详情"""
    mm = get_message_manager()
    if mm is None:
        return {"success": False, "error": "消息管理器未初始化"}

    message = mm.get_message(
        message_id,
        like_list=_liked_ids(request),
        dislike_list=_disliked_ids(request)
    )
    if message and _is_approved(message_id):
        return {"success": True, "message": message}
    return {"success": False, "error": "消息不存在"}


@router.post("/get_message_partitions/{message_id}")
async def get_message_partition(request: Request, message_id: int):
    """获取消息分区"""
    mm = get_message_manager()
    if mm is None:
        return {"success": False, "error": "消息管理器未初始化"}

    message = mm.get_message(
        message_id,
        like_list=_liked_ids(request),
        dislike_list=_disliked_ids(request)
    )
    if message and _is_approved(message_id):
        return {"success": True, "partition": message.get('tags', [])}
    return {"success": False, "error": "消息不存在"}


@router.post("/get_tags")
async def get_tags():
    """获取所有标签"""
    mm = get_message_manager()
    if mm is None:
        return []
    return list(mm.get_tags())


@router.post("/get_partition_messages")
async def get_partition_messages(request: Request):
    """获取分区消息 id 列表"""
    try:
        data = await request.json()
    except Exception:
        data = {}
    partition = str((data or {}).get('partition', ''))[:MAX_SEARCH_LENGTH]
    mm = get_message_manager()
    if mm is None:
        return {"success": True, "data": []}
    return {"success": True, "data": mm.get_tags_message_ids(partition)}


@router.post("/get_hot_messages")
async def get_hot_messages(request: Request):
    """获取热门消息"""
    mm = get_message_manager()
    if mm is None:
        return {"success": True, "messages": []}

    hot_messages = mm.get_hot_messages(
        like_list=_liked_ids(request),
        dislike_list=_disliked_ids(request)
    )
    return {
        "success": True,
        "messages": _filter_approved(hot_messages)
    }
