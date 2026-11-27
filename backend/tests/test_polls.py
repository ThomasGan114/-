"""
投票相关回归测试

覆盖这轮新增的「自定义选项」能力，以及旧二元投票数据的兼容：
  · 旧结构（只有 approve/oppose）读取时会归一化成 options 列表，票数不丢
  · 新结构 2–5 个选项的归一化、去重、票数统计
  · 选项校验：数量上下限、空值、重复、长度、非法类型
"""
from routes.polls import (
    OPTION_MAX_COUNT,
    OPTION_MAX_LENGTH,
    OPTION_MIN_COUNT,
    _normalize_poll,
    _to_public,
    _validate_option_texts,
)


def test_legacy_binary_poll_normalized_without_losing_votes():
    poll = {
        'id': 'legacy-poll',
        'title': '旧投票',
        'createdAt': '2026-01-01 00:00:00',
        'ended': False,
        'voters': {
            'approve': ['device-a-0001', 'device-a-0002'],
            'oppose': ['device-b-0001'],
        },
    }

    normalized = _normalize_poll(poll)

    assert [option['id'] for option in normalized['options']] == ['approve', 'oppose']
    assert [option['text'] for option in normalized['options']] == ['赞成', '反对']
    assert normalized['voters']['approve'] == ['device-a-0001', 'device-a-0002']
    assert normalized['voters']['oppose'] == ['device-b-0001']

    public = _to_public(normalized, 'device-a-0002')
    assert public['total'] == 3
    assert public['myVote'] == 'approve'
    assert public['options'][0]['count'] == 2
    # 旧字段保留给旧版前端
    assert public['approve'] == 2
    assert public['oppose'] == 1


def test_custom_three_options_roundtrip():
    poll = {
        'id': 'custom-poll',
        'title': '午饭吃什么',
        'createdAt': '2026-02-02 10:00:00',
        'ended': False,
        'options': [
            {'id': 'opt1', 'text': '食堂'},
            {'id': 'opt2', 'text': '外卖'},
            {'id': 'opt3', 'text': '便利店'},
        ],
        'voters': {
            'opt1': ['voter-00001'],
            'opt2': ['voter-00002', 'voter-00003'],
            'opt3': [],
        },
    }

    normalized = _normalize_poll(poll)
    assert len(normalized['options']) == 3

    public = _to_public(normalized, 'voter-00003')
    assert public['myVote'] == 'opt2'
    assert public['total'] == 3
    assert [option['count'] for option in public['options']] == [1, 2, 0]


def test_normalize_dirty_options_are_repaired():
    poll = {
        'id': 'dirty-poll',
        'title': '脏数据',
        'options': [
            {'id': 'dup', 'text': 'A'},
            {'id': 'dup', 'text': 'B'},
            {'text': ''},
            'C',
        ],
        'voters': {},
    }

    normalized = _normalize_poll(poll)
    option_ids = [option['id'] for option in normalized['options']]

    assert len(option_ids) == len(set(option_ids)), '选项 id 必须去重'
    assert [option['text'] for option in normalized['options']] == ['A', 'B', 'C']
    assert set(normalized['voters']) == set(option_ids)


def test_validate_option_texts_accepts_two_to_five():
    assert _validate_option_texts(['A', 'B']) == (['A', 'B'], '')
    five = [f'选项{i}' for i in range(OPTION_MAX_COUNT)]
    assert _validate_option_texts(five) == (five, '')


def test_validate_option_texts_rejects_bad_input():
    too_few = ['A']
    too_many = [f'选项{i}' for i in range(OPTION_MAX_COUNT + 1)]
    empty = ['A', '  ']
    duplicate = ['A', 'A']
    too_long = ['A', 'B' * (OPTION_MAX_LENGTH + 1)]

    cases = [
        (None, '选项格式不正确'),
        ('A,B', '选项格式不正确'),
        ([1, 2], '选项格式不正确'),
        (too_few, f'至少需要 {OPTION_MIN_COUNT} 个选项'),
        (too_many, f'最多支持 {OPTION_MAX_COUNT} 个选项'),
        (empty, '选项内容不能为空'),
        (duplicate, '选项内容不能重复'),
        (too_long, f'单个选项不能超过 {OPTION_MAX_LENGTH} 字'),
    ]

    for raw_options, expected_error in cases:
        texts, error = _validate_option_texts(raw_options)
        assert texts is None
        assert error == expected_error
