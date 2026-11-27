# 部署与运维

本文是校园墙的生产部署、环境变量、接口与运维细节。项目整体介绍见 [README.md](../README.md)。

## 1. 生产环境现状

> 记录于 2026-11，维护时以实际服务器配置为准。

| 部分 | 位置 / 配置 |
| --- | --- |
| 前端 | Netlify 站点（项目 `tranquil-beijinho-43aae8`），自定义域名 <https://sggzy.online>；证书由 Netlify 自动签发；从仓库 `main` 分支自动构建 |
| 后端 | 腾讯云服务器 `193.112.17.150`；代码目录 `/www/wwwroot/default/backend/backend`；虚拟环境 `/www/wwwroot/default/backend/venv` |
| 进程 | systemd 服务 `campuswall`：`venv/bin/uvicorn app:app --host 0.0.0.0 --port 5412 --no-proxy-headers`，`User=www`、`Restart=always`、开机自启 |
| 请求链路 | 浏览器 → Netlify（`/api/*`、`/static/*` 反向代理）→ `http://193.112.17.150:5412` |
| 数据 | `backend/data/`（SQLite 留言库）、`backend/static/uploads|tiny_files|avatars/`、`polls.json`、各类 JSON 记录，均在服务器上，不入库 |
| 日志 | `backend/logs/info.log`（业务日志，5MB × 3 轮转）、`backend/error.log`（未捕获异常）、`journalctl -u campuswall` |

### 待整改项

当前线上安全组仍然 `TCP:5412` 对 `0.0.0.0/0` 开放，Netlify 回源也是明文 HTTP。建议后续：

1. 用 Nginx + TLS 反代后端（示例见 [`deploy/nginx-campuswall.conf.example`](../deploy/nginx-campuswall.conf.example)），后端只监听 `127.0.0.1:5412`
2. Netlify 的源站地址改成 `https://后端域名`
3. 腾讯云安全组 / 宝塔防火墙只放行 80、443
4. 后端 `.env` 设置 `TRUSTED_PROXIES=127.0.0.1`，让限流看到真实客户端 IP

## 2. 环境变量

### 前端 `frontend/`

| 文件 | 作用 |
| --- | --- |
| `.env.development` | `npm run dev` 使用：`VITE_API_BASE_URL=http://localhost:5412/` |
| `.env.production` | `npm run build` 使用：`VITE_API_BASE_URL` 留空，请求走同源反向代理 |

`VITE_STATIC_URL` 控制静态资源前缀，留空时代码回退为 `/static/`。

### 后端 `backend/.env`

完整示例见 [`backend/.env.example`](../backend/.env.example)。

| 变量 | 说明 |
| --- | --- |
| `DEBUG` | 是否热重载，默认 `False` |
| `SECRET_KEY` | Cookie / 会话签名密钥，生产必须换成随机长字符串 |
| `ADMIN_USERNAME` / `ADMIN_PASSWORD` | 后台登录账号；密码只放 `.env`；管理员会话签名密钥由 `SECRET_KEY + ADMIN_PASSWORD` 派生，改密码会让旧会话全部失效 |
| `TRUSTED_PROXIES` | 受信任反向代理 IP/CIDR。留空 = 不信任 `X-Forwarded-For`；本机 Nginx 反代时填 `127.0.0.1` |
| `ENABLE_API_DOCS` | 是否开放 `/docs`、`/redoc`，默认 `False` |
| `HOST` / `PORT` | 监听地址与端口，默认 `0.0.0.0:5412` |
| `THUMBNAIL_HEIGHT` | 缩略图 / 视频预览图高度，默认 `240` |
| `WALL_SUBMIT_RATE_LIMIT` / `COMMENT_RATE_LIMIT` / `LIKE_RATE_LIMIT` | 发帖 / 评论 / 点赞限流次数（窗口各 60 秒，默认 10 / 30 / 120） |
| `MAX_COMMENTS_PER_MESSAGE` | 单条留言评论上限，默认 `500` |
| `ENFORCE_APPROVAL` | 审核门禁，默认 `False`；设为 `True` 后只有审核过的留言才公开 |
| `ORPHAN_CLEANUP_DAYS` | 孤儿上传文件保留天数，默认 `7`（每日自动清理） |
| `UPLOAD_CACHE_MAX_AGE` / `UPLOAD_CDN_CACHE_MAX_AGE` | 上传文件浏览器 / CDN 缓存秒数，默认 1 天 / 1 小时 |
| `SMTP_SERVER` / `SMTP_PORT` / `SENDER_EMAIL` / `EMAIL_SENDER_PASSWORD` | 邮件发送（126 邮箱需填客户端授权码，非登录密码） |
| `DB_HOST` / `DB_PASSWORD` | 预留，当前未使用 |

CORS 白名单在 [`backend/config.py`](../backend/config.py) 的 `ALLOWED_ORIGINS`；使用同源反向代理时无需额外配置。

## 3. 数据与运行时文件

以下文件由程序运行时读写，`git` 已忽略，**不要提交**：

| 路径 | 内容 |
| --- | --- |
| `backend/data/messages/messages.db` | 留言 SQLite 数据库 |
| `backend/data/upload_owners.json` | 上传文件归属映射（自动生成） |
| `backend/static/uploads/` | 上传的原图 / 视频 / 音频 / 文件 |
| `backend/static/tiny_files/` | 图片缩略图、视频预览图 |
| `backend/static/avatars/` | 头像 |
| `backend/static/chunks/` | 分片上传临时目录（启动/定时清理） |
| `backend/static/notice.json` | 当前公告 |
| `backend/polls.json` | 投票数据（选项、票数、设备标识） |
| `backend/admin_log.json`、`manage_message.json` | 管理员操作日志、审核记录 |
| `backend/logs/info.log`、`error.log` | 运行日志、错误日志 |
| `backend/.env` | 密钥配置 |
| `frontend/node_modules/`、`frontend/dist/`、`backend/.venv/` | 依赖与构建产物 |

备份脚本：[`deploy/backup.sh`](../deploy/backup.sh)；健康检查：[`deploy/healthcheck.sh`](../deploy/healthcheck.sh)。

## 4. 主要接口

| 前缀 | 来源 | 示例 |
| --- | --- | --- |
| `/api` | [`routes/api.py`](../backend/routes/api.py) | `GET /api/get_messages`、`POST /api/notice`、`POST /api/get_hot_messages`、`POST /api/get_tags`、`POST /api/get_partition_messages`、`POST /api/get_message_details/{id}` |
| `/api/wall` | [`routes/messages.py`](../backend/routes/messages.py) | `POST /api/wall/submit`、`POST /api/wall/comment/{id}`、`POST /api/wall/like/{id}`、`POST /api/wall/dislike/{id}` |
| `/api/admin` | [`routes/admin.py`](../backend/routes/admin.py) | `POST /api/admin/login`、`GET /api/admin/verify`、`GET /api/admin/api/messages`、`POST /api/admin/delete_message/{id}`、`GET/POST /api/admin/notice`、`GET /api/admin/log` |
| `/api/polls` | [`routes/polls.py`](../backend/routes/polls.py) | `GET /api/polls`、`POST /api/polls`、`POST /api/polls/{id}/vote`；管理员：`GET /api/polls/admin/list`、`POST /api/polls/admin/{id}/end`、`POST /api/polls/admin/{id}/delete` |
| `/user` | [`routes/users.py`](../backend/routes/users.py) | `GET /user/{id}/avatar`、`POST /user/login` |
| 其他 | [`app.py`](../backend/app.py) | `GET /health`、`POST /api/chunked_upload`、`POST /api/merge_chunks`、`POST /api/direct_upload` |
| 静态 | 只挂载三个公开子目录 | `/static/uploads/<file>`、`/static/tiny_files/<file>`、`/static/avatars/<file>` |

> 点赞 / 点踩 / 投票是否已操作，由服务端签名 Cookie 决定；所有管理接口要求 `admin_session` 签名会话 Cookie（登录接口除外）。

## 5. 前端部署（Netlify）

仓库根目录的 [`netlify.toml`](../netlify.toml) 已配置：

- **构建**：`base = frontend`、`command = npm run build`、`publish = dist`、`NODE_VERSION = 22`
- **反向代理**：`/api/*`、`/static/*` 转发到后端
- **SPA 回退**：`/* → /index.html 200`，保证 `/vote`、`/admin/polls` 等路由刷新不 404
- **安全头**：CSP、X-Frame-Options、Referrer-Policy、Permissions-Policy 等

发布方式：

1. Git 推送 `main` 后由 Netlify 自动构建；或
2. 本地 `npm run build` 后把 `frontend/dist` 打包成 zip，拖到 Netlify **Deploys** 页面；或
3. 使用 Netlify zip deploy API（注意不要依赖会卡住的 CLI）

## 6. 后端部署 / 升级

生产代码目录 `/www/wwwroot/default/backend/backend`，虚拟环境 `/www/wwwroot/default/backend/venv`。

```bash
# 1. 备份当前代码（推荐，排除敏感/数据文件）
cd /www/wwwroot/default/backend
tar -czf /www/backup-campuswall-code-$(date +%Y%m%d).tar.gz \
  --exclude='backend/.env' --exclude='backend/data' \
  --exclude='backend/static/uploads' --exclude='backend/static/tiny_files' \
  --exclude='backend/static/chunks' --exclude='backend/static/avatars' \
  --exclude='backend/logs' backend
chmod 600 /www/backup-campuswall-code-$(date +%Y%m%d).tar.gz

# 2. 上传并覆盖代码（zip 内顶层为 backend/）
cd /www/wwwroot/default/backend
unzip -o campuswall-backend-code.zip

# 3. 安装/更新依赖（Pillow 13 等）
venv/bin/pip install -r backend/requirements.txt

# 4. 重启并验证
chown -R www:www backend
systemctl restart campuswall
systemctl status campuswall --no-pager
curl -s http://127.0.0.1:5412/health      # 应返回 {"status":"ok"}
```

常用命令：

```bash
systemctl status campuswall --no-pager
systemctl restart campuswall
journalctl -u campuswall -n 80 --no-pager
tail -f /www/wwwroot/default/backend/backend/logs/info.log
ss -lntp | grep ':5412'
```

注意：

- 同一个 5412 端口只能有一个进程监听；用 systemd 管理时不要再手动前台跑 uvicorn
- 后端需要能常驻 Python 的环境（VPS / Docker / Render / Railway）；Netlify、Cloudflare Pages 只能托管前端
- 修改后端地址时，改 `netlify.toml` / `_redirects` 中的反向代理目标，或设置 `VITE_API_BASE_URL`

## 7. 运维建议

- **每日备份**：宝塔计划任务执行 `deploy/backup.sh`（备份 `data/`、上传目录、JSON 与 `.env`，默认保留 14 天）
- **健康检查**：定时执行 `deploy/healthcheck.sh`，失败时告警
- **HTTPS 源站**：按 `deploy/nginx-campuswall.conf.example` 配置 Nginx，并在 `.env` 设 `TRUSTED_PROXIES=127.0.0.1`
- **依赖升级**：CI 的 `pip-audit` / `npm audit` 失败时优先修依赖
- **磁盘**：关注 `static/uploads/`、`static/tiny_files/`、`logs/` 体积；上传有单 IP 每日配额和孤儿文件清理

## 8. 安全加固记录

### 第一轮（2026-11 上旬）

修复上传任意扩展名导致的同源 XSS、留言库可被直接下载、管理员明文密码存 cookie/localStorage、上传路径穿越、无鉴权管理接口、限流可绕过等问题；并修复后台审核不落库、点赞可刷负、投票可重投、评论视频假转码、缩略图模糊等。

升级后管理员需重新登录一次（旧明文 cookie 失效）；首次启动会自动把旧库 `static/messages/messages.db` 迁移到 `data/messages/messages.db`，数据不丢。

### 第二轮（2026-11 下旬）

- `Pillow` 升级到 `13.0.0`，修复上传图片处理相关的已知漏洞；CI 加入依赖扫描
- `.gitignore` 重写，敏感文件不再入库；历史跟踪的敏感文件已 `git rm --cached`
- 发帖 / 评论 / 点赞限流，单条留言评论上限
- 上传归属绑定（只允许引用自己上传的文件）、评论失败回滚、孤儿文件每日自动清理
- 写库深拷贝快照 + 失败日志，发布 / 评论 / 删除返回前落盘，停机 flush
- FFmpeg 转码超时与并发上限；图片缩略图同步生成
- CSP、COOP/CORP、Permissions-Policy、API `Cache-Control: no-store`
- 后台新增投票管理，权限细分，错误日志接入全局异常
- 新增 CI、备份脚本、健康检查、Nginx HTTPS 示例

## 9. Docker 参考

```dockerfile
FROM node:22-alpine AS frontend-build
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.13-slim
WORKDIR /app
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ ./
COPY --from=frontend-build /app/frontend/dist ./static
EXPOSE 5412
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "5412"]
```

> 该镜像只是把前端产物放进后端 `static/`；如需根路径 `/` 访问前端，需再加返回 `index.html` 的路由，或用 Nginx 反向代理。固定部署仍推荐前后端分离方案。

## 10. 可选子模块 pymongodb

独立的 Flask + MongoDB API 服务，与主流程解耦，当前未接入：

```bash
git submodule update --init --recursive
cd pymongodb
pip install -r requirements.txt
python run.py
```

详见 <https://github.com/renzhen666666/pymongodb>。
