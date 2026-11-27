# 深高园校园墙

深圳市高级中学高中园的校园匿名留言墙。无需登录即可匿名发帖、评论、点赞，支持图片 / 视频 / 音频上传、自定义投票、分区标签，适配手机与深浅色主题。

- 线上地址：<https://sggzy.online>
- 推荐环境：前端 Node.js 22 + 后端 Python 3.13
- 项目形态：前后端分离，前端部署在 Netlify，后端部署在 Linux 服务器（systemd + Uvicorn）

## 主要功能

- **匿名留言**：发帖、评论（含楼中楼回复）、点赞 / 点踩，无账号体系
- **多媒体**：图片、视频、音频、文档分片 / 直传，自动生成缩略图与视频预览图，支持在线预览
- **投票**：发起时自定义 2–5 个选项，条形图实时展示占比；每台设备限投一次，后台可结束 / 删除投票
- **浏览**：分区标签、搜索、按最新 / 最热 / 争议排序、热门留言
- **后台管理**：留言审核与删除、公告管理、投票管理、操作日志、错误日志、权限细分
- **体验**：响应式布局（桌面侧栏 / 手机底部导航）、跟随系统的深浅色主题、CSP 与安全响应头

## 技术路线

| 层次 | 技术 | 说明 |
| --- | --- | --- |
| 前端框架 | Vue 3（`<script setup>`）+ Vite 7 + Vue Router 4 | 单页应用，路由按页面懒加载 |
| UI / 交互 | 原生 CSS 变量设计系统 + Bootstrap 5 / Bootstrap Icons + dayjs | 深浅色 token、响应式、相对时间 |
| 请求 / 录音 | axios（`withCredentials`）+ `@breezystack/lamejs` | 统一接口层，浏览器端录制 MP3 |
| 后端框架 | FastAPI 0.142 + Uvicorn 0.54 | 异步 API、multipart 上传、静态文件 |
| 数据存储 | SQLite（留言） + JSON 文件（投票/公告/审核/日志） + 文件系统（上传） | 单机部署、无需外部数据库 |
| 媒体处理 | Pillow 13 + FFmpeg | 缩略图、视频预览图与 faststart 重封装 |
| 安全 | itsdangerous 签名 Cookie、HttpOnly 会话、限流、上传归属校验、CSP | 详见 [安全与数据](#安全与数据) |
| 部署 | Netlify（前端 + /api 反向代理）+ 腾讯云 Linux（后端）+ systemd | 前端 HTTPS 由 Netlify 提供 |
| 质量保障 | pytest、pip-audit、npm audit、GitHub Actions | 推送 / PR 自动跑测试和依赖扫描 |

## 项目结构

```text
campusWall/
├── frontend/                     # Vue 3 前端
│   ├── src/
│   │   ├── components/           # AppShell、MessageCard、PollCard、Modal、FilePreviewModal 等
│   │   ├── views/                # Home / Wall / Vote / Partition / MessageDetail / Admin*
│   │   ├── services/             # api.js 接口封装、polls.js 投票数据层
│   │   ├── composables/          # useTheme 主题切换
│   │   └── utils/                # 文件类型、toast、录音工具
│   ├── public/                   # 静态资源（theme-init.js、umami.js、_headers、_redirects）
│   └── vite.config.js
│
├── backend/                      # FastAPI 后端
│   ├── app.py                    # 入口：lifespan、中间件、上传接口、静态资源、/health
│   ├── routes/                   # api / messages / polls / admin / users 路由
│   ├── msg.py                    # 留言存储与内存索引（SQLite）
│   ├── tools.py                  # 上传、图片/视频处理、原子写
│   ├── rate_limit.py             # 接口限流
│   ├── upload_owners.py          # 上传文件归属校验
│   ├── cookies.py                # 签名 Cookie
│   ├── tests/                    # pytest 回归测试
│   └── requirements.txt
│
├── deploy/                       # 备份 / 健康检查 / Nginx HTTPS 示例
├── docs/deployment.md            # 部署、运维、升级与安全加固详情
├── .github/workflows/ci.yml      # CI：pytest + 依赖扫描 + 前端构建
├── netlify.toml                  # Netlify 构建与 /api、/static 反向代理
└── .gitignore                    # 屏蔽 .env、数据、上传、日志、备份包等
```

## 环境要求

| 依赖 | 版本 | 说明 |
| --- | --- | --- |
| Node.js | `^20.19` 或 `>=22.12` | Vite 7 的硬性要求，建议 22 LTS |
| npm | 随 Node 提供 | 仓库统一使用 npm（含 `package-lock.json`） |
| Python | 3.11+（线上 3.13） | FastAPI 后端与测试 |
| FFmpeg | 可选 | 视频预览图、faststart 重封装；不装仍可上传视频 |
| 操作系统 | Windows / Linux / macOS | 开发和部署均验证过 Linux |

## 快速开始

### 1. 后端（端口 5412）

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # 至少填 SECRET_KEY / ADMIN_PASSWORD
python app.py                 # 或 uvicorn app:app --host 0.0.0.0 --port 5412 --reload
```

访问 <http://127.0.0.1:5412/health>，应返回 `{"status":"ok"}`。

### 2. 前端（开发端口 5173）

```bash
cd frontend
npm install
npm run dev                   # http://localhost:5173
```

Vite 已把 `/api`、`/static`、`/health` 代理到 `http://localhost:5412`（见 [`vite.config.js`](frontend/vite.config.js)），本地开发需要前后端同时启动。

### 3. 构建 / 预览

```bash
cd frontend
npm run build                 # 产物在 dist/
npm run preview               # 本地预览构建结果
```

## 配置

### 前端环境文件

| 文件 | 用途 |
| --- | --- |
| `frontend/.env.development` | 开发：`VITE_API_BASE_URL=http://localhost:5412/` |
| `frontend/.env.production` | 生产：`VITE_API_BASE_URL` 留空，走同源反向代理 |

### 后端关键环境变量

完整清单见 [`backend/.env.example`](backend/.env.example)，常用的有：

| 变量 | 说明 |
| --- | --- |
| `SECRET_KEY` | Cookie / 会话签名密钥，生产必须替换为随机长字符串 |
| `ADMIN_USERNAME` / `ADMIN_PASSWORD` | 后台登录账号；密码只放 `.env`，修改后旧会话自动失效 |
| `HOST` / `PORT` | 后端监听地址，默认 `0.0.0.0:5412` |
| `TRUSTED_PROXIES` | 受信任反向代理 IP，本机 Nginx 反代时填 `127.0.0.1` |
| `ENABLE_API_DOCS` | 是否开放 `/docs`，生产保持 `False` |
| `ENFORCE_APPROVAL` | 审核门禁，默认 `False`（发布即公开） |
| 限流 / 清理 / 缓存 | `WALL_SUBMIT_RATE_LIMIT` 等，均有默认值，见 `.env.example` |

## 测试与 CI

```bash
# 后端：24 个回归测试（安全、投票、限流、上传归属、权限等）
cd backend && python -m pytest tests -q

# 前端：生产构建
cd frontend && npm run build
```

[CI](.github/workflows/ci.yml) 在 push / PR 时自动执行：后端 pytest、`pip-audit`、前端 `npm ci && npm run build`、`npm audit --omit=dev`。

## 部署

- **前端**：Netlify 构建 `frontend/`（`npm run build`，发布 `dist/`），`/api/*`、`/static/*` 通过 [`netlify.toml`](netlify.toml) 反向代理到后端
- **后端**：任意可常驻 Python 的 Linux 服务器，`systemd` 守护 `uvicorn app:app --host 0.0.0.0 --port 5412`
- **详细步骤**：生产环境路径、升级、备份、健康检查、Nginx HTTPS 与运维命令见 [docs/deployment.md](docs/deployment.md)

## 安全与数据

- **数据不上传仓库**：留言库 `backend/data/`、上传文件 `backend/static/uploads|tiny_files|avatars/`、投票与管理记录等运行时文件均由 [`.gitignore`](.gitignore) 屏蔽
- **认证**：后台使用 HttpOnly 签名会话 Cookie；点赞 / 点踩 / 投票设备标识同样使用服务端签名 Cookie
- **上传**：扩展名白名单 + 服务端重命名、路径穿越校验、上传归属绑定、孤儿文件定期清理
- **防滥用**：发帖 / 评论 / 点赞限流、单条留言评论上限、请求体大小限制
- **前端**：CSP、COOP/CORP、Permissions-Policy；统计脚本本地化托管
- **依赖**：Pillow 13（修复已知漏洞），CI 持续做依赖扫描

## 相关链接

- [后端说明](backend/README.md) · [前端说明](frontend/README.md)
- 部署与运维：[docs/deployment.md](docs/deployment.md)
- 可选子模块 `pymongodb`（Flask + MongoDB，独立仓库，当前未接入主流程）：<https://github.com/renzhen666666/pymongodb>
