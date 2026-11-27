"""
消息管理模块 - 使用 FastAPI 兼容的方式实现
"""
import random
import json
import shutil
import uuid
import time
import sqlite3
import os
import logging
import asyncio
import copy
import threading
from concurrent.futures import ThreadPoolExecutor, wait
from threading import Thread
from datetime import datetime
from typing import Dict, List, Optional, Set
from contextlib import contextmanager

from config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

# 单条留言的评论上限（防止一条留言被无限评论，导致整条留言 JSON 反复重写、越写越大）
MAX_COMMENTS_PER_MESSAGE = int(getattr(settings, 'MAX_COMMENTS_PER_MESSAGE', 500) or 500)

# 数据库文件路径
# 注意：**不能放在 static/ 下**。static 目录是公开静态目录（app.py 会挂载），
# 早期把 messages.db 放在 static/messages/ 里，等于把整个留言库挂到网上供任何人下载。
_DB_DIR = get_settings().LG_MESSAGES_PATH
DB_DIR = _DB_DIR
DB_NAME = os.path.join(_DB_DIR, 'messages.db')
# 旧位置（仅用于一次性迁移）
LEGACY_DB_NAME = os.path.join('static', 'messages', 'messages.db')

# 热门留言条数上限（按点赞量取前 N 条）
HOT_MESSAGES_LIMIT = 10

DELETE_MESSAGE_PATH = "deleted_messages"


def migrate_legacy_database() -> bool:
    """把旧位置 static/messages/messages.db 迁移到 data/messages/

    只在目标不存在且旧文件存在时移动；WAL/SHM 一起移动，避免丢数据。
    返回是否迁移成功。
    """
    if os.path.exists(DB_NAME) or not os.path.exists(LEGACY_DB_NAME):
        return False
    try:
        os.makedirs(DB_DIR, exist_ok=True)
        for suffix in ('', '-wal', '-shm'):
            source = LEGACY_DB_NAME + suffix
            if os.path.exists(source):
                shutil.move(source, DB_NAME + suffix)
        logger.warning(f"已将留言库从 {LEGACY_DB_NAME} 迁移到 {DB_NAME}")
        return True
    except OSError as error:
        logger.error(f"迁移留言库失败，继续使用旧位置: {error}")
        return False


def resolve_database_path() -> str:
    """返回实际使用的数据库路径（首次启动时自动迁移旧库）

    迁移失败时回退到旧位置，绝不因为路径变了就新建一个空库把原数据“藏”起来。
    """
    try:
        os.makedirs(DB_DIR, exist_ok=True)
    except OSError as error:
        logger.error(f"创建数据库目录失败 {DB_DIR}: {error}")
    if os.path.exists(DB_NAME):
        return DB_NAME
    if os.path.exists(LEGACY_DB_NAME):
        return DB_NAME if migrate_legacy_database() else LEGACY_DB_NAME
    return DB_NAME


class DatabaseManager:
    """数据库管理类 - 使用线程池处理所有数据库操作"""
    
    def __init__(self, db_path: str):
        self.db_path = db_path
        # 单线程池确保数据库操作串行化，避免并发冲突
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="DB-Writer")
        self._pending_lock = threading.Lock()
        self._pending_writes = 0
        self._write_errors = 0
        self._init_db()

    # ==================== 异步写入的可靠性包装 ====================

    def _submit(self, task, *args):
        """提交写库任务，统计在途任务并在失败时记录日志

        旧实现直接 executor.submit 后就不管了：写库异常会被线程池静默吞掉，
        停机时也可能把还没落盘的数据直接丢掉。这里补上失败日志与 flush 能力。
        """
        with self._pending_lock:
            self._pending_writes += 1

        def _runner():
            try:
                task(*args)
            except Exception as error:  # noqa: BLE001 - 写线程里必须兜住所有异常
                with self._pending_lock:
                    self._write_errors += 1
                logger.exception(f"数据库写入失败 {getattr(task, '__name__', task)}: {error}")
            finally:
                with self._pending_lock:
                    self._pending_writes -= 1

        self.executor.submit(_runner)

    def flush(self, timeout: float = 10.0) -> bool:
        """等待当前已提交的写库任务全部落盘（停机/关键操作前调用）"""
        try:
            future = self.executor.submit(lambda: None)
            done, _ = wait([future], timeout=timeout)
            return bool(done)
        except RuntimeError:
            return True  # 线程池已关闭

    def pending_writes(self) -> int:
        with self._pending_lock:
            return self._pending_writes

    def write_errors(self) -> int:
        with self._pending_lock:
            return self._write_errors

    def shutdown(self, wait_for_writes: bool = True) -> None:
        if wait_for_writes:
            self.flush(timeout=10)
        self.executor.shutdown(wait=wait_for_writes)
    
    @contextmanager
    def _get_connection(self):
        """获取数据库连接的上下文管理器"""
        conn = sqlite3.connect(self.db_path, isolation_level=None)
        conn.execute('PRAGMA journal_mode=WAL')
        conn.execute('PRAGMA synchronous=NORMAL')
        try:
            yield conn
        finally:
            conn.close()
    
    def _init_db(self):
        """初始化数据库表"""
        with self._get_connection() as conn:
            conn.execute('''
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY,
                    data TEXT
                )
            ''')
            conn.execute('''
                CREATE TABLE IF NOT EXISTS partitions (
                    tag TEXT,
                    message_id INTEGER,
                    PRIMARY KEY (tag, message_id)
                )
            ''')
    
    # ==================== 同步读取操作 ====================
    
    def load_all_messages(self) -> Dict[int, dict]:
        """加载所有消息（同步）"""
        with self._get_connection() as conn:
            cursor = conn.execute('SELECT id, data FROM messages')
            return {row[0]: json.loads(row[1]) for row in cursor.fetchall()}
    
    def load_message(self, msg_id: int) -> Optional[dict]:
        """加载单条消息（同步）"""
        with self._get_connection() as conn:
            cursor = conn.execute('SELECT data FROM messages WHERE id=?', (msg_id,))
            row = cursor.fetchone()
            return json.loads(row[0]) if row else None
    
    def load_partitions(self) -> Dict[str, Set[int]]:
        """加载所有分区数据（同步）"""
        with self._get_connection() as conn:
            cursor = conn.execute('SELECT tag, message_id FROM partitions')
            partitions: Dict[str, Set[int]] = {}
            for tag, msg_id in cursor.fetchall():
                if tag not in partitions:
                    partitions[tag] = set()
                partitions[tag].add(msg_id)
            return partitions
    
    def get_partition_messages(self, tag: str) -> List[int]:
        """获取指定分区的消息ID列表（同步）"""
        with self._get_connection() as conn:
            cursor = conn.execute('SELECT message_id FROM partitions WHERE tag=?', (tag,))
            return [row[0] for row in cursor.fetchall()]
    
    def get_all_tags(self) -> Set[str]:
        """获取所有标签（同步）"""
        with self._get_connection() as conn:
            cursor = conn.execute('SELECT DISTINCT tag FROM partitions')
            return {row[0] for row in cursor.fetchall()}
    
    # ==================== 异步写入操作 ====================
    
    def save_message(self, msg_id: int, data: dict):
        """保存消息（异步，在独立线程中执行）"""
        self._submit(self._save_message_sync, msg_id, data)
    
    def _save_message_sync(self, msg_id: int, data: dict):
        with self._get_connection() as conn:
            json_data = json.dumps(data, ensure_ascii=False)
            conn.execute('''
                INSERT INTO messages (id, data) VALUES (?, ?)
                ON CONFLICT(id) DO UPDATE SET data=?
            ''', (msg_id, json_data, json_data))
    
    def delete_message_from_db(self, msg_id: int):
        """删除消息（异步）"""
        self._submit(self._delete_message_sync, msg_id)
    
    def _delete_message_sync(self, msg_id: int):
        with self._get_connection() as conn:
            conn.execute('DELETE FROM messages WHERE id=?', (msg_id,))
    
    def add_partition(self, tag: str, message_id: int):
        """添加分区（异步）"""
        self._submit(self._add_partition_sync, tag, message_id)
    
    def _add_partition_sync(self, tag: str, message_id: int):
        with self._get_connection() as conn:
            conn.execute('INSERT OR IGNORE INTO partitions (tag, message_id) VALUES (?, ?)', (tag, message_id))
    
    def remove_partition(self, tag: str, message_id: int):
        """移除分区（异步）"""
        self._submit(self._remove_partition_sync, tag, message_id)
    
    def _remove_partition_sync(self, tag: str, message_id: int):
        with self._get_connection() as conn:
            conn.execute('DELETE FROM partitions WHERE tag=? AND message_id=?', (tag, message_id))
    
    def remove_all_partitions_for_message(self, message_id: int):
        """移除消息的所有分区（异步）"""
        self._submit(self._remove_all_partitions_sync, message_id)
    
    def _remove_all_partitions_sync(self, message_id: int):
        with self._get_connection() as conn:
            conn.execute('DELETE FROM partitions WHERE message_id=?', (message_id,))
    
    def remove_partition_tag(self, tag: str):
        """删除整个标签分区（异步）"""
        self._submit(self._remove_partition_tag_sync, tag)
    
    def _remove_partition_tag_sync(self, tag: str):
        with self._get_connection() as conn:
            conn.execute('DELETE FROM partitions WHERE tag=?', (tag,))


class Message:
    def __init__(self, db_manager: DatabaseManager, msg_id: int, info: Optional[dict] = None):
        self.db_manager = db_manager
        self.id = msg_id
        
        if info is not None:
            self.info = info.copy()
        else:
            self.info = db_manager.load_message(msg_id)
            if self.info is None:
                self.info = {'id': msg_id}
        
        # 确保默认字段存在
        if 'comments' not in self.info:
            self.info['comments'] = []
        if 'files' not in self.info:
            self.info['files'] = []
        if 'likes' not in self.info:
            self.info['likes'] = 0
        if 'dislikes' not in self.info:
            self.info['dislikes'] = 0
    
    def save(self):
        """异步保存到数据库

        先深拷贝当前状态再交给写线程：JSON 序列化发生在另一个线程里，
        如果直接传 self.info 引用，主线程 concurrently 追加评论/改点赞数时，
        序列化可能读到「正在变化」的对象（甚至抛 RuntimeError）导致这次写入丢失。
        """
        self.db_manager.save_message(self.id, copy.deepcopy(self.info))
    
    def comment(self, text: str, files: List[str] = None, refer: str = '', refer_id: str = '') -> dict:
        if files is None:
            files = []
        comment = {
            'id': uuid.uuid4().hex,
            'text': text,
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'likes': 0,
            'dislikes': 0,
            'files': files
        }
        if refer:
            comment['refer'] = refer
        if refer_id:
            comment['refer_id'] = refer_id
        
        self.info['comments'].append(comment)
        self.save()
        return comment
    
    def like(self):
        self.info['likes'] = int(self.info.get('likes') or 0) + 1
        self.save()

    def like_cancel(self):
        # 下限 0：客户端提交的"已点赞"状态不可信，旧实现能把点赞数减成负数
        self.info['likes'] = max(0, int(self.info.get('likes') or 0) - 1)
        self.save()

    def dislike(self):
        self.info['dislikes'] = int(self.info.get('dislikes') or 0) + 1
        self.save()

    def dislike_cancel(self):
        self.info['dislikes'] = max(0, int(self.info.get('dislikes') or 0) - 1)
        self.save()
    
    def delete_comment(self, comment_id: str):
        self.info['comments'] = [c for c in self.info['comments'] if c['id'] != comment_id]
        self.save()
    
    def __str__(self):
        return str(self.info)


class PartitionManager:
    """分区管理类 - 基于内存和DatabaseManager"""
    
    def __init__(self, db_manager: DatabaseManager):
        self.db_manager = db_manager
        self.tags: Set[str] = set()
        self._partition_cache: Dict[str, List[int]] = {}
        self._load_from_db()
    
    def _load_from_db(self):
        """从数据库加载分区数据到内存"""
        partitions = self.db_manager.load_partitions()
        self.tags = set(partitions.keys())
        self._partition_cache = {tag: list(msg_ids) for tag, msg_ids in partitions.items()}
    
    def find_partition(self, query: str) -> str:
        """查找匹配的分区（模糊匹配）"""
        for key in self.tags:
            if (query.lower() in key.lower()) or (key.lower() in query.lower()):
                return key
        return query
    
    def add_partition(self, tag: str, message_id: int) -> str:
        """添加分区"""
        tag = self.find_partition(tag)
        
        # 异步保存到数据库
        self.db_manager.add_partition(tag, message_id)
        
        # 更新内存缓存
        self.tags.add(tag)
        if tag not in self._partition_cache:
            self._partition_cache[tag] = []
        if message_id not in self._partition_cache[tag]:
            self._partition_cache[tag].append(message_id)
        
        return tag
    
    def get_partition_messages(self, tag: str) -> List[int]:
        """获取分区的消息列表（从内存获取）"""
        return self._partition_cache.get(tag, [])
    
    def get_tags(self) -> Set[str]:
        """获取所有标签（从内存获取）"""
        return self.tags
    
    def delete_partition(self, tag: str):
        """删除整个分区"""
        self.db_manager.remove_partition_tag(tag)
        self.tags.discard(tag)
        self._partition_cache.pop(tag, None)
    
    def delete_message(self, message: dict):
        """从分区中删除消息"""
        partitions = message.get('partitions', [])
        if partitions:
            for partition in partitions:
                self.db_manager.remove_partition(partition, message['id'])
                if partition in self._partition_cache:
                    self._partition_cache[partition] = [
                        m for m in self._partition_cache[partition] if m != message['id']
                    ]
        else:
            self.delete_message_from_all_tags(message['id'])
    
    def delete_message_from_all_tags(self, message_id: int):
        """从所有标签中删除消息"""
        self.db_manager.remove_all_partitions_for_message(message_id)
        for tag in self._partition_cache:
            self._partition_cache[tag] = [
                m for m in self._partition_cache[tag] if m != message_id
            ]


class MessageManagerClass:
    """消息管理类 - 核心业务逻辑"""
    
    def __init__(self, message_dir: str, db_path: Optional[str] = None):
        self.message_dir = message_dir
        self.db_manager = DatabaseManager(db_path or DB_NAME)
        self.partitionManager = PartitionManager(self.db_manager)
        self.msgMap: Dict[int, Message] = dict()
        self._list_cache: Optional[List[dict]] = None
        self._hot_dirty = False
        self.hot_messages: List[dict] = []
        
        self._load_messages_to_memory()
        self.hot_messages = self.refresh_hot_messages()
        self.auto_update()
    
    def _load_messages_to_memory(self):
        """从数据库加载所有消息到内存"""
        messages_data = self.db_manager.load_all_messages()
        for msg_id, msg_info in messages_data.items():
            self.msgMap[int(msg_id)] = Message(
                db_manager=self.db_manager,
                msg_id=msg_id,
                info=msg_info
            )
        self._invalidate_list_cache()
    
    def auto_update(self):
        Thread(target=self.auto_refresh_hot_messages, daemon=True).start()
    
    def auto_refresh_hot_messages(self):
        while True:
            self.refresh_hot_messages()
            time.sleep(3600)
    
    def get_tags_message_ids(self, query: str) -> List[int]:
        query = self.partitionManager.find_partition(query)
        return self.partitionManager.get_partition_messages(query)
    
    def get_message(self, msg_id: int, like_list: List[int] = None, dislike_list: List[int] = None) -> Optional[dict]:
        if like_list is None:
            like_list = []
        if dislike_list is None:
            dislike_list = []
        msg = self.msgMap.get(msg_id)
        if not msg:
            return None
        return self.deal_like_action(msg.info, like_list, dislike_list)
    
    def is_message_exist(self, msg_id: int) -> bool:
        return msg_id in self.msgMap
    
    def deal_like_action(self, msg: dict, like_list: List[int], dislike_list: List[int]) -> dict:
        """给返回给前端的消息副本打上"我是否点赞/点踩"

        注意：必须返回副本。旧实现直接往内存里那条消息上写 liked/disliked，
        这些字段是"每个请求者各不相同"的，写进去后还会被后续 save() 落进数据库。
        """
        msg_id = int(msg['id'])
        result = dict(msg)
        result['liked'] = msg_id in like_list
        result['disliked'] = msg_id in dislike_list
        return result

    def get_all_messages(self) -> List[dict]:
        return self.get_message_list()

    def get_all_messages_id_list(self) -> List[int]:
        return [msg['id'] for msg in self.get_message_list()]

    def get_message_list(self) -> List[dict]:
        """消息列表（缓存；成员变化时才重建，避免每个请求都重新分配一遍）"""
        if self._list_cache is None:
            self._list_cache = [msg.info for msg in self.msgMap.values()]
        return self._list_cache

    def _invalidate_list_cache(self):
        self._list_cache = None

    def post_message(self, text: str, files: List[str] = None, tags: List[str] = None) -> int:
        """发布新消息"""
        if files is None:
            files = []
        if tags is None:
            tags = []
        
        message_id = self.create_id()
        message = {
            'id': message_id,
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'text': text,
            'files': files,
            'likes': 0,
            'dislikes': 0,
            'tags': tags,
            'comments': []
        }
        
        # 处理分区
        partitions = []
        for tag in tags:
            partitions.append(self.partitionManager.add_partition(tag, message_id))
        message['partitions'] = partitions
        
        # 创建消息对象
        msg = Message(db_manager=self.db_manager, msg_id=message_id, info=message)
        msg.save()

        self.msgMap[int(message_id)] = msg
        self._invalidate_list_cache()
        self._hot_dirty = True
        
        return message_id
    
    def get_messages_page(self, like_list: List[int] = None, dislike_list: List[int] = None,
                          sort: str = 'newest', word: str = '', filter_type: str = '',
                          start: int = 0, end: int = 20) -> tuple:
        """分页查询：排序/搜索后只对当前页的留言做「点赞状态副本」

        返回 (当前页消息列表, 过滤后的总数)。公开列表接口用它，避免每次请求
        都把全部留言复制一遍（留言多时内存/CPU 开销明显）。
        """
        if like_list is None:
            like_list = []
        if dislike_list is None:
            dislike_list = []
        messages = self.search_messages(self.get_message_list(), word)
        messages = self.filter_messages(messages, filter_type)
        messages = self.sort_messages(messages, sort)
        total = len(messages)
        page_messages = messages[start:end] if end > start else []
        return (
            [self.deal_like_action(msg, like_list, dislike_list) for msg in page_messages],
            total,
        )

    def get_messages(self, like_list: List[int] = None, dislike_list: List[int] = None, 
                     sort: str = 'newest', word: str = '', filter_type: str = '') -> List[dict]:
        if like_list is None:
            like_list = []
        if dislike_list is None:
            dislike_list = []
        
        # 搜索
        messages = self.search_messages(self.get_message_list(), word)
        # 过滤
        messages = self.filter_messages(messages, filter_type)
        # 排序
        messages = self.sort_messages(messages, sort)
        # 处理点赞状态
        messages = self.deal_with_messages(messages, like_list, dislike_list)
        
        return messages
    
    def comment_message(self, id: int, text: str, files: List[str] = None, 
                        refer: str = '', refer_id: str = '') -> dict:
        if files is None:
            files = []
        msg = self.msgMap.get(id)
        if msg:
            comments = msg.info.get('comments')
            if isinstance(comments, list) and len(comments) >= MAX_COMMENTS_PER_MESSAGE:
                return {
                    'success': False,
                    'error': f'该留言的评论数已达上限（{MAX_COMMENTS_PER_MESSAGE} 条）',
                }
            comment = msg.comment(text, files, refer=refer, refer_id=refer_id)
            return {'success': True, "comment": comment}
        return {'success': False, 'error': '留言不存在。'}
    
    def like_message(self, id: int, like_list: List[int]) -> dict:
        msg = self.msgMap.get(id)
        if msg:
            if id not in like_list:
                msg.like()
                self._hot_dirty = True
                return {'success': True, 'likes': msg.info['likes'], 'action': 'like'}
            else:
                msg.like_cancel()
                self._hot_dirty = True
                return {'success': True, 'likes': msg.info['likes'], 'action': 'cancel'}
        return {'success': False, 'error': '留言不存在。'}
    
    def dislike_message(self, id: int, dislike_list: List[int]) -> dict:
        msg = self.msgMap.get(id)
        if msg:
            self._hot_dirty = True
            if id not in dislike_list:
                msg.dislike()
                return {'success': True, 'dislikes': msg.info['dislikes'], 'action': 'dislike'}
            else:
                msg.dislike_cancel()
                return {'success': True, 'dislikes': msg.info['dislikes'], 'action': 'cancel'}
        return {'success': False, 'error': '留言不存在。'}
    
    def search_messages(self, messages: List[dict], word: str) -> List[dict]:
        needle = (word or '').strip().lower()
        if not needle:
            return messages
        return [
            msg for msg in messages
            if needle in str(msg.get('text') or '').lower()
            or any(needle in str(tag).lower() for tag in (msg.get('tags') or []))
        ]
    
    def filter_messages(self, messages: List[dict], filter_critical: str) -> List[dict]:
        if filter_critical == 'files':
            messages = [msg for msg in messages if msg.get('files')]
        return messages
    
    def sort_messages(self, messages: List[dict], sort: str) -> List[dict]:
        messages.sort(key=lambda x: str(x.get('timestamp') or ''), reverse=True)
        if sort == 'likes':
            messages.sort(key=lambda x: int(x.get('likes') or 0), reverse=True)
        elif sort == 'dislikes':
            messages.sort(key=lambda x: int(x.get('dislikes') or 0), reverse=True)
        return messages
    
    def deal_with_messages(self, messages: List[dict], like_list: List[int], dislike_list: List[int]) -> List[dict]:
        return [self.deal_like_action(msg, like_list, dislike_list) for msg in messages]
    
    def delete_message(self, msg_id: int) -> dict:
        msg = self.msgMap.get(msg_id)
        if not msg:
            return {'success': False, 'message': '消息不存在或已被删除'}
        # 同步清理分区索引：旧实现只删消息本身，分区表里会残留已删消息的 ID，
        # 导致分区页拿到不存在的 id（点进去 404 / 空白）
        try:
            self.partitionManager.delete_message(msg.info)
        except Exception as error:  # 分区清理失败不应阻塞删帖
            logger.exception(f"清理消息 {msg_id} 的分区失败: {error}")
        self.db_manager.delete_message_from_db(msg_id)
        self.msgMap.pop(msg_id, None)
        self._invalidate_list_cache()
        self._hot_dirty = True
        return {'success': True, 'message': '删除成功。'}
    
    def delete_comment(self, message_id: int, comment_id: str) -> dict:
        msg = self.msgMap.get(message_id)
        if msg:
            msg.delete_comment(comment_id)
            self._hot_dirty = True
            return {'success': True, 'message': '评论删除成功。'}
        return {'success': False, 'message': '消息不存在或已被删除'}
    
    def flush_writes(self, timeout: float = 5.0) -> bool:
        """等待已提交的写库任务落盘（用户可见的写操作在返回前调用，保证不丢）"""
        try:
            return self.db_manager.flush(timeout=timeout)
        except Exception as error:  # noqa: BLE001
            logger.warning(f'等待数据库写入失败: {error}')
            return False

    def shutdown(self) -> None:
        """停机前把在途写库任务落盘，避免丢最近的操作"""
        try:
            self.db_manager.shutdown(wait_for_writes=True)
        except Exception as error:  # noqa: BLE001
            logger.warning(f'关闭数据库写入线程失败: {error}')

    def create_id(self) -> int:
        """随机 7 位留言 ID（随机空间约 900 万，重复概率极低）"""
        msg_id = random.randint(1000000, 9999999)
        while msg_id in self.msgMap:
            msg_id = random.randint(1000000, 9999999)
        return msg_id
    
    def get_tags(self) -> Set[str]:
        return self.partitionManager.get_tags()
    
    def refresh_hot_messages(self) -> List[dict]:
        """热门留言 = 全站**点赞量最高**的前 10 条

        只统计有点赞（likes > 0）的留言，点赞相同再按评论数多者优先，
        仍相同则新发布的排前面。刷新时机：服务启动时 + 点赞变化后的下一次读取 + 每小时兜底。
        """
        messages = [
            m for m in self.get_all_messages() if int(m.get('likes') or 0) > 0
        ]

        def sort_key(message: dict):
            try:
                timestamp = datetime.strptime(str(message.get('timestamp') or ''), '%Y-%m-%d %H:%M:%S')
            except (TypeError, ValueError):
                timestamp = datetime.min
            return (
                int(message.get('likes') or 0),
                len(message.get('comments') or []),
                timestamp,
            )

        messages.sort(key=sort_key, reverse=True)
        self.hot_messages = messages[:HOT_MESSAGES_LIMIT]
        self._hot_dirty = False
        return self.hot_messages

    def get_hot_messages(self, like_list: List[int] = None, dislike_list: List[int] = None) -> List[dict]:
        if like_list is None:
            like_list = []
        if dislike_list is None:
            dislike_list = []
        if self._hot_dirty:
            self.refresh_hot_messages()
        hot_messages = self.deal_with_messages(self.hot_messages, like_list, dislike_list)
        return hot_messages


# 全局消息管理器实例
MessageManager: Optional[MessageManagerClass] = None


def init_message_manager(message_dir: str):
    """初始化消息管理器"""
    global MessageManager
    MessageManager = MessageManagerClass(message_dir, db_path=resolve_database_path())
    return MessageManager
