"""
配置管理模块
"""
import os
from typing import Set
from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache


class Settings(BaseSettings):
    """应用配置"""
    # 基础配置
    APP_NAME: str = "深高园校园墙 API"
    DEBUG: bool = False
    SECRET_KEY: str = "your-secret-key-change-in-production"

    # 管理员账号（务必在 .env 里设置 ADMIN_PASSWORD，不要写进仓库；
    # 未设置时会回退到 managers.json，但该文件可能被提交，存在泄露风险）
    ADMIN_USERNAME: str = "admin"
    ADMIN_PASSWORD: str = ""
    
    # 服务器配置
    HOST: str = "0.0.0.0"
    PORT: int = 5412
    
    # 文件上传配置
    UPLOAD_FOLDER: str = os.path.join('static', 'uploads')
    # 允许上传的扩展名（必须与 tools.is_image_file / is_video_file 及前端
    # frontend/src/utils/fileTypes.js 保持一致，否则会出现"能选不能传/能传不能播"）
    ALLOWED_EXTENSIONS: Set[str] = {
        'txt', 'pdf', 'png', 'jpg', 'jpeg', 'gif', 'webp', 'bmp', 'avif',
        'mp3', 'wav', 'm4a', 'aac', 'flac', 'ogg', 'mid', 'midi',
        'avi', 'mp4', 'mov', 'webm', 'mkv', 'flv', 'm4v', '3gp', 'apk'
    }
    MAX_CONTENT_LENGTH: int = 500 * 1024 * 1024  # 500MB
    # 上传体积上限（服务端强制，此前只有一个从未被使用的 MAX_CONTENT_LENGTH）
    CHUNK_UPLOAD_MAX_BYTES: int = 12 * 1024 * 1024       # 单个分片
    FILE_UPLOAD_MAX_BYTES: int = 100 * 1024 * 1024       # 单个文件（分片合并后）
    DIRECT_UPLOAD_MAX_BYTES: int = 25 * 1024 * 1024      # 直传单文件
    COMMENT_UPLOAD_MAX_BYTES: int = 25 * 1024 * 1024     # 评论单个附件
    COMMENT_UPLOAD_TOTAL_BYTES: int = 50 * 1024 * 1024   # 一条评论的附件总量
    UPLOAD_QUOTA_BYTES_PER_IP: int = 1024 * 1024 * 1024  # 单 IP 每天最多上传 1GB
    CHUNK_FOLDER: str = os.path.join('static', 'chunks')
    MESSAGE_PAGE_SIZE: int = 15

    # ==================== 反滥用 / 频率限制 ====================
    # 说明：限流按「后端看到的客户端 IP」统计；经过 Netlify 反代时看到的是出口 IP，
    # 如果以后走本机 Nginx，请设置 TRUSTED_PROXIES 让 request.client.host 还原成真实 IP。
    WALL_SUBMIT_RATE_LIMIT: int = 10       # 窗口内最多发几条留言
    WALL_SUBMIT_RATE_WINDOW: int = 60      # 秒
    COMMENT_RATE_LIMIT: int = 30          # 窗口内最多发几条评论
    COMMENT_RATE_WINDOW: int = 60
    LIKE_RATE_LIMIT: int = 120            # 窗口内最多点赞/点踩次数
    LIKE_RATE_WINDOW: int = 60
    MAX_COMMENTS_PER_MESSAGE: int = 500   # 单条留言的评论上限（防止单条留言无限膨胀）

    # 上传文件归属映射：记录文件属于哪台设备，避免 A 的文件被 B 挂到自己的留言上
    UPLOAD_OWNER_FILE: str = os.path.join('data', 'upload_owners.json')
    UPLOAD_OWNER_MAX_ENTRIES: int = 20000

    # 孤儿文件自动清理（未被任何留言/评论引用的上传文件）
    ORPHAN_CLEANUP_DAYS: int = 7
    ORPHAN_CLEANUP_INTERVAL_HOURS: int = 24

    # 静态资源缓存：文件是 uuid 命名的不可变文件，可以长缓存；
    # 但删除留言后 CDN/浏览器仍可能命中旧缓存，所以 TTL 不宜过长。
    UPLOAD_CACHE_MAX_AGE: int = 24 * 60 * 60       # 浏览器缓存 1 天
    UPLOAD_CDN_CACHE_MAX_AGE: int = 60 * 60        # Netlify 边缘缓存 1 小时

    # 审核门禁：默认 False（保持现有行为：发布即公开）。
    # 设为 True 后，只有管理员在后台「审核」过的留言才会出现在公开列表/详情/热门里。
    ENFORCE_APPROVAL: bool = False

    # 缩略图/视频预览图高度（早期 100px 在高分屏上明显糊，改用 240px）
    THUMBNAIL_HEIGHT: int = 240

    # 日志：单个文件 5MB，保留 3 份（此前 FileHandler 无轮转，日志会无限增长）
    LOG_MAX_BYTES: int = 5 * 1024 * 1024
    LOG_BACKUP_COUNT: int = 3

    # 是否开放 /docs、/redoc（默认关闭，避免生产直接暴露接口文档）
    ENABLE_API_DOCS: bool = False

    # 消息存储路径（**不要放在 static/ 下面**：那个目录是公开静态目录，
    # 放里面等于把整个留言库（SQLite 文件）挂到网上给任何人下载）
    LG_MESSAGES_PATH: str = os.path.join('data', 'messages')
    DELETED_MESSAGES_PATH: str = os.path.join('data', 'deleted_messages')

    # 受信任的反向代理（逗号分隔的 IP / CIDR）。留空 = 不信任任何 X-Forwarded-For，
    # 这样 request.client.host 就是真实 TCP 对端，登录/投票限流无法靠伪造请求头绕过。
    # 以后把前端迁到本机 Nginx 反代时，填 127.0.0.1 即可。
    TRUSTED_PROXIES: str = ""
    
    # 邮件配置
    SMTP_SERVER: str = ""
    SMTP_PORT: int = 465
    SENDER_EMAIL: str = ""
    EMAIL_SENDER_PASSWORD: str = ""
    
    # 数据库配置
    DB_HOST: str = ""
    DB_PASSWORD: str = ""
    
    # 头像文件夹
    AVATAR_FOLDER: str = os.path.join('static', 'avatars')
    
    # Session 配置
    SESSION_COOKIE_SAMESITE: str = "Lax"
    SESSION_COOKIE_SECURE: bool = False
    SESSION_COOKIE_HTTPONLY: bool = False
    SESSION_MAX_AGE: int = 7 * 24 * 60 * 60  # 7天

    # CORS 配置
    ALLOWED_ORIGINS: list = [
        "http://localhost:5173",
        "http://localhost:5174",
        "http://192.168.1.4:5173",
        "http://127.0.0.1:5173",
        "https://wall.long-gao.com",
        "https://wall-eo.long-gao.com",
        "https://vue-longgaowall.pages.dev",
        "https://longgaowall.pages.dev",
        "https://lgwall2-frontend.edgeone.app/",
        "https://wall-test.long-gao.com"
    ]

    model_config = SettingsConfigDict(env_file='.env', extra='ignore')


@lru_cache()
def get_settings() -> Settings:
    """获取配置单例"""
    return Settings()


# 为了兼容原有代码，提供 config 字典形式
class Config:
    def __init__(self):
        settings = get_settings()
        self.config = {
            "UPLOAD_FOLDER": settings.UPLOAD_FOLDER,
            "ALLOWED_EXTENSIONS": settings.ALLOWED_EXTENSIONS,
            "MAX_CONTENT_LENGTH": settings.MAX_CONTENT_LENGTH,
            "CHUNK_FOLDER": settings.CHUNK_FOLDER,
            "MESSAGE_PAGE_SIZE": settings.MESSAGE_PAGE_SIZE,
            "lg_messages_path": settings.LG_MESSAGES_PATH,
            "deleted_messages_path": settings.DELETED_MESSAGES_PATH,
            "smtp_server": settings.SMTP_SERVER,
            "smtp_port": settings.SMTP_PORT,
            "sender_email": settings.SENDER_EMAIL,
            "email_sender_password": settings.EMAIL_SENDER_PASSWORD,
            "db_host": settings.DB_HOST,
            "db_password": settings.DB_PASSWORD,
            "AVATAR_FOLDER": settings.AVATAR_FOLDER,
            "CHUNK_UPLOAD_MAX_BYTES": settings.CHUNK_UPLOAD_MAX_BYTES,
            "FILE_UPLOAD_MAX_BYTES": settings.FILE_UPLOAD_MAX_BYTES,
            "DIRECT_UPLOAD_MAX_BYTES": settings.DIRECT_UPLOAD_MAX_BYTES,
            "COMMENT_UPLOAD_MAX_BYTES": settings.COMMENT_UPLOAD_MAX_BYTES,
            "COMMENT_UPLOAD_TOTAL_BYTES": settings.COMMENT_UPLOAD_TOTAL_BYTES,
            "UPLOAD_QUOTA_BYTES_PER_IP": settings.UPLOAD_QUOTA_BYTES_PER_IP,
            "TRUSTED_PROXIES": settings.TRUSTED_PROXIES,
            "THUMBNAIL_HEIGHT": settings.THUMBNAIL_HEIGHT,
            "LOG_MAX_BYTES": settings.LOG_MAX_BYTES,
            "LOG_BACKUP_COUNT": settings.LOG_BACKUP_COUNT,
            "ENABLE_API_DOCS": settings.ENABLE_API_DOCS,
            "WALL_SUBMIT_RATE_LIMIT": settings.WALL_SUBMIT_RATE_LIMIT,
            "WALL_SUBMIT_RATE_WINDOW": settings.WALL_SUBMIT_RATE_WINDOW,
            "COMMENT_RATE_LIMIT": settings.COMMENT_RATE_LIMIT,
            "COMMENT_RATE_WINDOW": settings.COMMENT_RATE_WINDOW,
            "LIKE_RATE_LIMIT": settings.LIKE_RATE_LIMIT,
            "LIKE_RATE_WINDOW": settings.LIKE_RATE_WINDOW,
            "MAX_COMMENTS_PER_MESSAGE": settings.MAX_COMMENTS_PER_MESSAGE,
            "UPLOAD_OWNER_FILE": settings.UPLOAD_OWNER_FILE,
            "UPLOAD_OWNER_MAX_ENTRIES": settings.UPLOAD_OWNER_MAX_ENTRIES,
            "ORPHAN_CLEANUP_DAYS": settings.ORPHAN_CLEANUP_DAYS,
            "ORPHAN_CLEANUP_INTERVAL_HOURS": settings.ORPHAN_CLEANUP_INTERVAL_HOURS,
            "UPLOAD_CACHE_MAX_AGE": settings.UPLOAD_CACHE_MAX_AGE,
            "UPLOAD_CDN_CACHE_MAX_AGE": settings.UPLOAD_CDN_CACHE_MAX_AGE,
            "ENFORCE_APPROVAL": settings.ENFORCE_APPROVAL,
        }


def cfg():
    return Config()
