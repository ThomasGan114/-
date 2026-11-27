"""
安全相关回归测试

覆盖这一轮修掉的关键漏洞，避免以后改回去：
  · 上传落盘扩展名白名单 / 文件名清洗（存储型 XSS、路径穿越）
  · 分片 fileKey 校验
  · 过期分片清理
  · 孤儿文件清理不会误删视频预览图
  · 点赞数不会被减成负数
  · 签名 cookie 被篡改后不可用
  · 留言库不在公开静态目录下；公开静态目录只有白名单内的三个
"""
import os
import time

import pytest


def test_build_stored_filename_rejects_xss_extensions():
    from tools import build_stored_filename

    for name in ('evil.html', 'evil.svg', 'evil.js', 'evil.php', '../../evil.html'):
        with pytest.raises(ValueError):
            build_stored_filename(name)


def test_build_stored_filename_strips_path_and_keeps_whitelisted_ext():
    from tools import build_stored_filename

    stored = build_stored_filename('../../图片/测试 图.PNG')
    assert '/' not in stored and '\\' not in stored
    assert stored.endswith('.PNG')
    # uuid_ 前缀 + 文件名
    assert stored.split('_', 1)[1] == '测试 图.PNG'


def test_file_key_validation():
    from tools import is_valid_file_key

    assert is_valid_file_key('abc123_XYZ-9')
    for bad in ('', '../x', 'a/b', 'x' * 81, '中文', 'a b'):
        assert not is_valid_file_key(bad)


def test_cleanup_stale_chunk_dirs(tmp_path):
    from tools import cleanup_stale_chunk_dirs

    stale = tmp_path / 'stale'
    fresh = tmp_path / 'fresh'
    stale.mkdir()
    fresh.mkdir()
    (stale / '00000.chunk').write_bytes(b'x')
    old = time.time() - 48 * 3600
    os.utime(stale, (old, old))

    removed = cleanup_stale_chunk_dirs(str(tmp_path), max_age_hours=24)
    assert removed == 1
    assert not stale.exists()
    assert fresh.exists()


def test_clean_orphans_keeps_video_poster(tmp_path):
    """视频预览图 <视频名>.jpg 必须视为被引用，不能被当成孤儿删掉"""
    import clean_orphans

    tiny = tmp_path / 'tiny'
    tiny.mkdir()
    poster = tiny / 'abc.mp4.jpg'
    poster.write_bytes(b'x')
    thumbnail = tiny / 'abc.jpg'
    thumbnail.write_bytes(b'x')
    orphan = tiny / 'dead.jpg'
    orphan.write_bytes(b'x')

    kept, orphans = clean_orphans.scan(str(tiny), {'abc.mp4', 'abc.jpg'}, 0)
    names = [name for name, _ in orphans]
    assert 'abc.mp4.jpg' not in names
    assert 'abc.jpg' not in names
    assert 'dead.jpg' in names


def test_like_cancel_never_goes_negative():
    from msg import Message

    class DummyDB:
        def __init__(self):
            self.saved = []

        def save_message(self, msg_id, data):
            self.saved.append((msg_id, dict(data)))

    message = Message(DummyDB(), 1, {'id': 1, 'likes': 0, 'dislikes': 0})
    message.like_cancel()
    assert message.info['likes'] == 0
    message.dislike_cancel()
    assert message.info['dislikes'] == 0


def test_signed_cookie_tamper_is_rejected():
    from cookies import _serializer

    serializer = _serializer('campuswall.liked')
    token = serializer.dumps([1, 2, 3])
    assert serializer.loads(token) == [1, 2, 3]
    with pytest.raises(Exception):
        serializer.loads(token[:-2] + 'xx')


def test_database_is_not_inside_public_static_directory():
    from config import get_settings

    settings = get_settings()
    normalized = os.path.normpath(settings.LG_MESSAGES_PATH).replace('\\', '/')
    assert not normalized.startswith('static'), f'留言库不能放在公开静态目录: {normalized}'


def test_public_static_mounts_are_whitelisted():
    import app as app_module

    mount_paths = sorted(
        route.path for route in app_module.app.routes
        if type(route).__name__ == 'Mount' and route.path.startswith('/static')
    )
    assert mount_paths == ['/static/avatars', '/static/tiny_files', '/static/uploads']


def test_pending_review_ids_are_deduplicated():
    from routes import admin

    ids = admin.get_approved_ids()
    assert len(ids) == len(set(ids))
