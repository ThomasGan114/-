#!/usr/bin/env python3
"""
重建缩略图 / 视频预览图

背景：缩略图高度从 100px 提升到 240px（高分屏上不再糊），但已上传的媒体
还留着旧的小图。本脚本扫描留言库里被引用的所有图片与视频，重新生成缩略图。

用法（在 /www/wwwroot/default/backend/backend 目录下，用 venv 的 python）：
  /www/wwwroot/default/backend/venv/bin/python rebuild_tiny_files.py           # 预演
  /www/wwwroot/default/backend/venv/bin/python rebuild_tiny_files.py --apply   # 真正重建

只处理 static/tiny_files，不动原始上传文件。
"""
import argparse
import json
import os
import shutil
import sqlite3
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except (AttributeError, ValueError):
    pass


def resolve_db_path():
    """留言库位置：新版本在 data/messages/，旧版本在 static/messages/"""
    for relative in (('data', 'messages', 'messages.db'), ('static', 'messages', 'messages.db')):
        candidate = os.path.join(BASE, *relative)
        if os.path.exists(candidate):
            return candidate
    return os.path.join(BASE, 'data', 'messages', 'messages.db')


DB_PATH = resolve_db_path()
UPLOADS = os.path.join(BASE, 'static', 'uploads')
TINY = os.path.join(BASE, 'static', 'tiny_files')

VIDEO_EXTS = {'.mp4', '.m4v', '.mov', '.avi', '.mkv', '.webm', '.flv', '.wmv', '.3gp', '.ts', '.mts', '.ogg'}
IMAGE_EXTS = {'.png', '.jpg', '.jpeg', '.gif', '.webp', '.bmp', '.avif'}


def collect_files(db_path):
    """收集留言 + 评论里引用的所有文件名"""
    if not os.path.exists(db_path):
        raise SystemExit(f'[X] 找不到留言库：{db_path}')
    conn = sqlite3.connect(db_path)
    try:
        rows = conn.execute('select data from messages').fetchall()
    finally:
        conn.close()

    names = set()
    for (raw,) in rows:
        try:
            info = json.loads(raw)
        except (TypeError, ValueError):
            continue
        for name in (info.get('files') or []):
            if isinstance(name, str) and name:
                names.add(name)
        for comment in (info.get('comments') or []):
            for name in (comment.get('files') or []):
                if isinstance(name, str) and name:
                    names.add(name)
    return names


def main():
    parser = argparse.ArgumentParser(description='按新的缩略图尺寸重建 tiny_files')
    parser.add_argument('--apply', action='store_true', help='真正执行（默认只统计）')
    parser.add_argument('--height', type=int, default=None, help='缩略图高度，默认按 config.THUMBNAIL_HEIGHT')
    args = parser.parse_args()

    try:
        from tools import making_tiny_files, settings
    except ModuleNotFoundError as error:
        venv_python = os.path.join(os.path.dirname(os.path.dirname(BASE)), 'venv', 'bin', 'python')
        raise SystemExit(
            f'[X] 缺少依赖模块：{error.name}\n'
            f'    请用 venv 的 python 运行：{venv_python} rebuild_tiny_files.py'
        )

    height = args.height or int(getattr(settings, 'THUMBNAIL_HEIGHT', 240) or 240)
    names = sorted(collect_files(DB_PATH))
    targets = []
    for name in names:
        extension = os.path.splitext(name.lower())[1]
        if extension in IMAGE_EXTS or extension in VIDEO_EXTS:
            if os.path.isfile(os.path.join(UPLOADS, name)):
                targets.append(name)

    print('=' * 64)
    print('缩略图重建' + ('（执行模式）' if args.apply else '（预演模式，不会改动文件）'))
    print(f'目标高度 : {height}px')
    print(f'待处理   : {len(targets)} 个（图片 {sum(1 for n in targets if os.path.splitext(n.lower())[1] in IMAGE_EXTS)}、视频 {sum(1 for n in targets if os.path.splitext(n.lower())[1] in VIDEO_EXTS)}）')
    print('=' * 64)

    if not args.apply:
        print('\n预演结束。确认后执行：')
        print('  /www/wwwroot/default/backend/venv/bin/python rebuild_tiny_files.py --apply')
        return

    # 清掉旧缩略图后统一重建（文件名规则不变，前端无需改动）
    for name in targets:
        tiny_path = os.path.join(TINY, name)
        poster_path = os.path.join(TINY, name + '.jpg')
        for path in (tiny_path, poster_path):
            try:
                if os.path.isfile(path):
                    os.remove(path)
            except OSError:
                pass

    ok = 0
    if args.height:
        # 自定义高度时逐批调用（making_tiny_files 默认读 config 高度）
        from tools import make_video_poster, resize_image
        for index, name in enumerate(targets, 1):
            print(f'[{index}/{len(targets)}] {name} ... ', end='', flush=True)
            try:
                extension = os.path.splitext(name.lower())[1]
                if extension in IMAGE_EXTS:
                    resize_image(os.path.join(UPLOADS, name), os.path.join(TINY, name), base_height=args.height)
                    success = True
                else:
                    success = make_video_poster(os.path.join(UPLOADS, name), os.path.join(TINY, name + '.jpg'), height=args.height)
                print('OK' if success else 'FAILED')
                ok += 1 if success else 0
            except Exception as error:
                print(f'FAILED ({error})')
    else:
        results = making_tiny_files(targets)
        ok = len(results)
        print(f'已生成 {ok} 个')

    print('\n' + '=' * 64)
    print(f'完成：{ok}/{len(targets)}')
    print('=' * 64)


if __name__ == '__main__':
    main()
