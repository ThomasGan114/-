#!/usr/bin/env bash
# 简单健康检查：建议用宝塔「计划任务」每 5 分钟跑一次，失败时发邮件/通知
#
# 用法：
#   SITE_URL=https://sggzy.online bash deploy/healthcheck.sh
# 返回 0 表示正常，1 表示异常（curl 失败或 /health 不是 ok）
set -u

SITE_URL="${SITE_URL:-https://sggzy.online}"
TIMEOUT="${TIMEOUT:-10}"

response="$(curl -fsS --max-time "$TIMEOUT" "$SITE_URL/health" 2>/dev/null || true)"
if echo "$response" | grep -q '"status":"ok"'; then
  echo "OK: $SITE_URL/health -> $response"
  exit 0
fi

echo "FAIL: $SITE_URL/health -> ${response:-<空响应>}" >&2
exit 1
