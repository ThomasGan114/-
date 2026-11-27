"""
反滥用 / 数据可靠性相关回归测试

覆盖：
  · 滑动窗口限流器
  · 上传文件归属绑定（含历史文件兼容）
  · 单条留言评论上限、列表分页
  · 审核门禁的公开列表过滤逻辑
"""
import os

import msg
import rate_limit
import upload_owners


# ==================== 限流 ====================

def test_sliding_window_limiter_blocks_after_limit():
    limiter = rate_limit.SlidingWindowLimiter()

    for _ in range(3):
        allowed, retry_after = limiter.hit('k', limit=3, window_seconds=60)
        assert allowed is True
        assert retry_after == 0

    allowed, retry_after = limiter.hit('k', limit=3, window_seconds=60)
    assert allowed is False
    assert retry_after >= 1


def test_sliding_window_expires_after_window():
    limiter = rate_limit.SlidingWindowLimiter()
    assert limiter.hit('k', limit=1, window_seconds=0.05)[0] is True
    assert limiter.hit('k', limit=1, window_seconds=0.05)[0] is False

    import time
    time.sleep(0.08)
    assert limiter.hit('k', limit=1, window_seconds=0.05)[0] is True


def test_sliding_window_limits_are_per_key():
    limiter = rate_limit.SlidingWindowLimiter()
    assert limiter.hit('ip-a', limit=1, window_seconds=60)[0] is True
    assert limiter.hit('ip-b', limit=1, window_seconds=60)[0] is True
    assert limiter.hit('ip-a', limit=1, window_seconds=60)[0] is False


def test_check_rate_limit_helper(monkeypatch):
    rate_limit.reset_rate_limits()
    allowed, _ = rate_limit.check_rate_limit('bucket', '127.0.0.1', 2, 60)
    assert allowed is True
    rate_limit.check_rate_limit('bucket', '127.0.0.1', 2, 60)
    allowed, retry_after = rate_limit.check_rate_limit('bucket', '127.0.0.1', 2, 60)
    assert allowed is False and retry_after >= 1
    rate_limit.reset_rate_limits()


# ==================== 上传归属 ====================

def test_upload_owner_binding(monkeypatch, tmp_path):
    owner_file = tmp_path / 'upload_owners.json'
    monkeypatch.setattr(upload_owners, '_file_path', lambda: str(owner_file))

    upload_owners.record_owners(['a.png', 'b.png'], 'device-owner')
    assert upload_owners.owner_of('a.png') == 'device-owner'

    allowed, rejected = upload_owners.filter_allowed_by_owner(
        ['a.png', 'legacy.png'], 'device-owner'
    )
    assert allowed == ['a.png', 'legacy.png']  # 自己的文件 + 无归属的旧文件
    assert rejected == []

    allowed, rejected = upload_owners.filter_allowed_by_owner(
        ['a.png', 'legacy.png'], 'device-other'
    )
    assert allowed == ['legacy.png']
    assert rejected == ['a.png']

    # 清理不存在的文件记录
    removed = upload_owners.prune(7, existing_files=['a.png'])
    assert removed == 1
    assert upload_owners.owner_of('a.png') == 'device-owner'
    assert upload_owners.owner_of('b.png') is None
    assert os.path.exists(owner_file)


# ==================== 评论上限 / 分页 ====================

def _make_manager(tmp_path):
    manager = msg.MessageManagerClass(
        message_dir=str(tmp_path / 'messages'),
        db_path=str(tmp_path / 'messages.db'),
    )
    return manager


def test_comment_limit_and_pagination(tmp_path, monkeypatch):
    monkeypatch.setattr(msg, 'MAX_COMMENTS_PER_MESSAGE', 2)
    manager = _make_manager(tmp_path)
    try:
        message_id = manager.post_message('测试分页与评论上限', files=[], tags=['测试'])

        first = manager.comment_message(message_id, '第一条评论')
        second = manager.comment_message(message_id, '第二条评论')
        third = manager.comment_message(message_id, '第三条评论')
        assert first['success'] is True
        assert second['success'] is True
        assert third['success'] is False
        assert '上限' in third['error']

        manager.flush_writes()
        page, total = manager.get_messages_page(start=0, end=10)
        assert total == 1
        assert page[0]['id'] == message_id
        assert len(page[0]['comments']) == 2

        empty_page, total = manager.get_messages_page(start=10, end=20)
        assert empty_page == []
        assert total == 1
    finally:
        manager.shutdown()


# ==================== 审核门禁过滤 ====================

def test_approval_filter(monkeypatch):
    from routes import api

    monkeypatch.setattr(api.settings, 'ENFORCE_APPROVAL', True, raising=False)
    monkeypatch.setattr(api, '_approved_id_set', lambda: {1})

    messages = [{'id': 1}, {'id': 2}]
    filtered = api._filter_approved(messages)
    assert filtered == [{'id': 1}]
    assert api._is_approved(1) is True
    assert api._is_approved(2) is False
