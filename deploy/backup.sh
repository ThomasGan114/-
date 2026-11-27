#!/usr/bin/env bash
# 校园墙数据备份脚本（建议用宝塔「计划任务」每天执行一次）
#
# 备份内容：
#   · data/                   留言 SQLite 数据库
#   · static/uploads、tiny_files、avatars   用户上传的图片/视频/头像
#   · polls.json、admin_log.json、manage_message.json、static/notice.json
#   · backend/.env            （包含密钥，备份文件权限务必设为 600）
#
# 用法：
#   BACKEND_DIR=/www/wwwroot/default/backend/backend \
#   BACKUP_DIR=/www/backups/campuswall \
#   KEEP_DAYS=14 \
#   bash deploy/backup.sh
set -euo pipefail

BACKEND_DIR="${BACKEND_DIR:-/www/wwwroot/default/backend/backend}"
BACKUP_DIR="${BACKUP_DIR:-/www/backups/campuswall}"
KEEP_DAYS="${KEEP_DAYS:-14}"

if [ ! -d "$BACKEND_DIR" ]; then
  echo "后端目录不存在: $BACKEND_DIR" >&2
  exit 1
fi

mkdir -p "$BACKUP_DIR"
chmod 700 "$BACKUP_DIR" 2>/dev/null || true

STAMP="$(date +%Y%m%d-%H%M%S)"
TARGET="$BACKUP_DIR/campuswall-$STAMP.tar.gz"

# 分片目录（static/chunks）是临时上传数据，不需要备份
cd "$BACKEND_DIR"
tar -czf "$TARGET" \
  --exclude='static/chunks' \
  --exclude='logs' \
  --exclude='__pycache__' \
  data \
  static/uploads \
  static/tiny_files \
  static/avatars \
  static/notice.json \
  polls.json \
  admin_log.json \
  manage_message.json \
  managers.json \
  .env 2>/dev/null || true

chmod 600 "$TARGET"
echo "备份完成: $TARGET ($(du -h "$TARGET" | cut -f1))"

# 清理超过 KEEP_DAYS 天的旧备份
find "$BACKUP_DIR" -name 'campuswall-*.tar.gz' -type f -mtime "+$KEEP_DAYS" -delete
echo "已清理 $KEEP_DAYS 天前的旧备份"
