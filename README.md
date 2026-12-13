# 数知学伴 · 基于苏格拉底式对话的大学生数学智能学伴系统

第 01 阶段为访客可浏览的 UI 与工程基础。只调用本地健康接口，无需账号、教材、外部模型或密钥。目标和草稿在内存中，刷新后清空。所有管理页均可访问，请勿接入真实学生数据或将开发服务器公开。

## 本地启动
Linux 或 macOS Bash，Python 3.12（含 venv 和 pip），Node.js 22.12+（本次使用 24），npm 11。首次安装需访问 PyPI 与 npm。进入项目根目录后执行以下命令。已有 .env 时保留原文件，先确认 DATABASE_URL 为本地开发库。

```bash
test -f .env || cp .env.example .env
bash scripts/setup.sh
bash scripts/api.sh run
```

第二个终端在项目根目录启动前端。

```bash
npm --prefix frontend run dev
```

打开 http://127.0.0.1:3000/ ，管理端为 /admin 。两个进程分别用 Ctrl+C 停止。setup.sh 创建 .venv、按锁文件安装 Python 依赖、升级迁移并执行 npm ci。npm ci 会重装前端依赖。只升级数据库时执行 bash scripts/api.sh db upgrade。

根目录 .env 可省略。DATABASE_URL 留空使用 data/learning.sqlite，LOG_LEVEL 默认为 INFO。VITE_API_BASE 为浏览器可见的相对接口前缀 /api，API_PROXY 仅用于开发代理，指向本地 Flask。所有 VITE_ 变量都可能进入浏览器，严禁写入密钥。

## 验证
先启动两个服务，再在根目录运行。已安装 Chromium 时可使用下方命令，否则先进入 frontend 执行 npx playwright install chromium，回到根目录并去掉 CHROMIUM_PATH 前缀。

```bash
curl -f http://127.0.0.1:5000/api/health
curl -f http://127.0.0.1:3000/api/health
bash scripts/api.sh db current
(cd backend && ../.venv/bin/python -m pytest -q)
npm --prefix frontend run typecheck
npm --prefix frontend run build
CHROMIUM_PATH=/usr/bin/chromium npm --prefix frontend test
```

## 故障定位
- 页面报告连接失败时先检查 5000，再查 3000 的代理请求。若端口占用，用 bash scripts/api.sh run --port 5001 并同步修改 API_PROXY，重启 Vite。
- 前端端口冲突时同步调整 frontend/vite.config.ts 和 playwright.config.ts。开发服务默认只监听 127.0.0.1。
- pip 启动器异常时使用 .venv/bin/python -m pip。无法写入 SQLite 时检查 data 权限与当前数据库地址。迁移版本不符时先备份，按 docs/DATABASE.md 处理，禁止直接改版本号。
- 查看 docs/ARCHITECTURE.md、docs/API.md、docs/progress/PAGES.md、docs/testing/TEST_REPORT.md 和 docs/progress/HANDOFF.md 获取详细约定。
- 更换前端依赖后若遇 504 Outdated Optimize Dep，停止旧 Vite 并用 npm --prefix frontend run dev -- --force 重新预构建，再刷新页面。
