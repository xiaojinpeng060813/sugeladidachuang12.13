# 第 01 阶段验证 · 2026-12-13

Linux，Node 24.22.3，npm 11.19.1，Python 3.12.14，系统 Chromium。命令默认从项目根目录执行。测试仅使用临时输入和空 SQLite，未调用模型、未产生研究数据。

|项目|实际命令或操作|结果|
|---|---|---|
|检查|pwd、ls -la、find、git status --short --branch、node -v、npm -v、python3 -V、python3 -m pip -V|初始工作区无有效仓库，独立子目录 git init|
|依赖|python3 -m venv .venv、.venv/bin/python -m pip install -r backend/requirements.txt、.venv/bin/python -m pip check|成功，依赖一致|
|复现安装|隔离副本 cp .env.example .env，bash scripts/setup.sh（指定本地 npm 缓存）|锁文件安装、db upgrade、npm ci 完成，94 个 npm 包|
|前端|在 frontend 执行 npm run typecheck 和 npm run build|均退出 0，最终构建 8.77 秒|
|迁移|scripts/api.sh db init、db revision --rev-id 0001 -m baseline、db upgrade、db downgrade base、db upgrade、db current、db check|0001 (head)，模型无待迁移差异。init 和 revision 仅首次生成时运行|
|恢复|按 docs/DATABASE.md 在隔离副本用 sqlite3.Connection.backup，移走原库、升级、移走新库、复制备份、db current、db upgrade、PRAGMA integrity_check|恢复 0001，ok|
|后端|cd backend 后 ../.venv/bin/python -m pytest -q|4 通过，含正常、404/405、503 和脱敏 500|
|启动|scripts/api.sh run 和 frontend 下 npm run dev|5000 与 3000 监听成功|
|连通|curl -i http://127.0.0.1:5000/api/health，curl -fsS http://127.0.0.1:3000/api/health|两端均返回 {"status":"ok"}，浏览器另断言代理响应 200 和页面服务在线|
|忽略|git check-ignore .env .env.local data/learning.sqlite students/test.csv .venv/bin/python backups/a.bak frontend/dist/index.html frontend/node_modules/vue/package.json example.log|全部匹配，另查 .env.example 未被忽略|
|日志|检查 Flask 输出中的 ERROR、Traceback 及 5xx|未发现，Werkzeug 提示开发服务器不适合生产|

## 首轮失败与处理
- 环境 pip 文件解释器失效，改用 Python 模块调用。默认缓存不可写，安装时禁用缓存或指定工作区缓存。
- Vite 默认监听 ::1 导致 IPv4 连接被拒绝。显式绑定 127.0.0.1 后重测。
- 首次构建遇到 Chat.vue 数组缺闭括号，修复后生产构建通过。证据详情选择器同时匹配按钮和抽屉标题，改用精确按钮角色。
- 依赖安装提示 lucide-vue-next 已弃用，迁至 @lucide/vue。热切换后旧 Vite 预构建返回 504 Outdated Optimize Dep，三组导航控制台断言失败。重启 Vite 后重新执行整套测试。npm 提示 esbuild 安装脚本尚未显式列入 allowScripts，未阻止本次安装或构建。测试进程有终端颜色环境变量冲突提示。

## 最终浏览器回归

在 frontend 执行 `CHROMIUM_PATH=/usr/bin/chromium CAPTURE=1 npm test -- --output=../../work/last`，6 项通过，52.3 秒。

- 1440×960、768×1024、390×844 各点击 36 个导航入口，核对标题、抽屉关闭、文档宽度不超视口。3 项均通过，导航期间控制台错误、警告和页面异常为零。逐页映射见 ../progress/PAGES.md。
- 首次 Tab 焦点、目标确认、草稿、长公式预览与手机宽度、历史折叠、清空确认、证据详情通过。
- 单独拦截一次健康请求模拟断线，重试走真实服务器并恢复在线。该负例不计入正常导航控制台统计。
- 已有草稿时新问题替换确认通过。

未验证实体设备、跨浏览器、完整键盘及读屏流程、性能、生产部署、PostgreSQL 与后续业务。视口断言不能替代人工可用性评审。

## 2026-12-13 第 02 阶段

基线 main 937d578，工作区干净，原 pytest 4 通过，npm --prefix frontend run typecheck 成功，bash scripts/api.sh db current 为 0001。无总纲和代理指令文件。沿用既有锁与环境。

|实际命令|结果|
|---|---|
|bash scripts/api.sh db migrate --rev-id 0002 -m business、bash scripts/api.sh db upgrade、bash scripts/api.sh db check|生成九表并升级，模型无差异|
|在 backend 执行 ../.venv/bin/python -m pytest -q|最终 9 通过，16.02 秒。测试从 0001 升级，独立旧表标记仍可读|
|npm --prefix frontend run typecheck|通过|
|npm --prefix frontend run build|通过，25.28 秒|
|CHROMIUM_PATH=/usr/bin/chromium bash scripts/browser-test.sh|最终 8 通过，47.9 秒。独立 SQLite、随机管理员凭证、Flask 5117 和 Vite 3117，代理 health 返回 ok|
|git diff --check|未发现空白错误|

后端验证注册、哈希、失败登录、过期与撤销、角色注入、学生越权、跨会话、跨课程、角色审计、内容筛选分页、消息顺序、长度、模式隔离、真实未配置失败与用量未知。服务替身测试两种响应格式、超时、错误、无效响应和一次重试。浏览器在 1440×960、768×1024、390×844 检查已登录账号 34 个入口及宽度，注册登录另测。覆盖临时目标、长公式、草稿、断线重试、证据入口、模拟消息刷新、非法公式回退、HTML 文本、权限跳转、登出、管理端录课和停用题目。

开发时模板引号和编辑脚本转义错误已修复。首轮 pytest 8 通过但有 12 条迁移弃用警告，改用 db.engine 后复跑无此警告。首次浏览器 7 通过，增加管理录题后 8 通过。终端颜色提示不影响结果。真实外部模型 PENDING_EXTERNAL，未产生费用。未实测供应商 HTTPS、真实费用、部署、Windows、PostgreSQL 或真实学生数据升级。其他未覆盖操作见 PHASE02.md。

## 03 隔离验收
Linux Python 3.12，临时 SQLite 和自编样例。开发前 9 项后端、类型检查与构建通过，db current 0002。未改开发库。
- .venv/bin/python -m pip install pypdf python-docx Pillow，pip check 依赖一致。
- bash scripts/api.sh db migrate --rev-id 0003 -m knowledge 生成 8 表。临时 DATABASE_URL 下执行 bash scripts/api.sh db upgrade 0002，插入测试课程，db upgrade 0003、db downgrade 0002、db upgrade 0003、db check。各轮旧课程可读，PRAGMA foreign_key_check 无异常，模型无待迁移差异。
- backend 下 ../.venv/bin/python -m pytest -q --tb=short 首次 11 通过 2 失败，Benchmark.query 覆盖 ORM 属性，改成 prompt 映射后 13 通过，新增版本和协议测试后 16 通过，8.19 秒。含 PDF、混合页、DOCX、TXT、MD、PNG、JPEG、损坏、重复、大小、路径、权限、重试、审核与停用、循环、降级和人工指标算例。
- npm --prefix frontend run typecheck 与 npm --prefix frontend run build 成功，构建 25.53 秒。
- CHROMIUM_PATH=/usr/bin/chromium bash scripts/browser-test.sh 原 8 项通过，加入上传、审核、降级检索及真实文件定位后 9 项通过，54.7 秒。含 1440、768、390 宽度导航和代理 health。颜色和非交互密码提示警告未影响运行。
- git diff --check 通过。真实模型、向量、OCR、真实教材、人工质量集、实体 Windows 和生产负载未验证。图谱编辑、索引和人工核验表单未逐项浏览器点击。

## 第 04 阶段实测（独立 SQLite 测试库）
基线 92aa916，代码 0003，工作目录旧库 0002 未改动。原后端 16 项通过，类型检查通过，Chromium 9 项通过。以下为更新后结果。

|实际命令或步骤|结果|
|---|---|
|.venv/bin/python -m pip check|通过，实际使用 SymPy 1.14.0 和 mpmath 1.3.0|
|临时 DATABASE_URL 下 bash scripts/api.sh db upgrade、db downgrade 0003、db upgrade、db current、db check|旧会话保留，restricted 默认假，外键检查无异常，0004 head，无新差异。浏览器脚本另跑空库全链升级|
|backend 中 ../.venv/bin/python -m pytest -q --tb=short|56 passed，52.87 秒。含权限、知识、结构校验、数学、历史、降级与幂等|
|npm --prefix frontend run typecheck|通过，包含最新测试后再次运行通过|
|npm --prefix frontend run build|通过，Vite 29.34 秒|
|CHROMIUM_PATH=/usr/bin/chromium bash scripts/browser-test.sh|11 passed，44.3 秒。真实 Flask、Vite、健康检查和浏览器，1440×960、768×1024、390×844 路由。教学流程、无提示和 HTML/公式注入样例在默认视口|
|git diff --check|通过|

一次并发回归中固定等待两秒导致代理 500，Vite 日志为后端端口 ECONNREFUSED。脚本改成分别探测后端和代理后，10 项两次通过，新增安全用例后 11 项通过。非交互管理员初始化有 getpass 回显警告，仅使用一次性测试口令。
本地真实运行 SymPy 和关键词。MOCK_TESTED 对话、结构化模型、模型冲突及候选引用使用模拟或替身，未对外付费。PENDING_REVIEW 连续与可导、链式法则两案例仍需教师审核。未验证真实模型、真实向量、OCR、授权教材质量、生产并发与安全、Windows 实机、PostgreSQL 和正式教学效果。

## 第 05 阶段 2026-12-14
基线 f1520ba。项目开发库 db current 为 0002，未对它执行迁移。基线后端 56 项、Chromium 11 项、类型检查均通过。工作区没有 PROJECT_MASTER.md、AGENTS.md 或旧 research 三文档。保留前四个迁移。

|实际命令|最终结果|
|---|---|
|backend 中 ../.venv/bin/python -m pytest -q --tb=short|75 passed，63.01 秒，含 19 项新增测试|
|npm --prefix frontend run typecheck|退出码 0|
|npm --prefix frontend run build|成功 21.48 秒，主 JS 228.81 kB|
|CHROMIUM_PATH=/usr/bin/chromium bash scripts/browser-test.sh|12 passed，53.1 秒。真实本地 API、临时 SQLite、Chromium 1440/768/390 导航及手机作答回看。模型为 mock|
|隔离 DATABASE_URL，bash scripts/api.sh db upgrade、db downgrade 0004、db upgrade、db check|0005，模拟旧账号和会话保留，PRAGMA foreign_key_check 空，无待生成差异|
|git diff --check|通过|

首次迁移初始 JSON 被解释成绑定参数，修正后改用新的隔离库重跑。画像在课程有知识但无快照时入口消失，已修复并重跑。测试夹具的提取文字与原文不符返回 400，改用真实片段后重跑。主包原先超过 500 kB，拆分题库页面后解决。测试脚本非交互创建临时管理员存在 getpass 警告。
未验证 Windows 实机、实体手机、PostgreSQL、生产并发、真实教学模型、向量、OCR、实际教学效果、全套人工题审、正式研究流程及大样本统计。浏览器未逐个触发所有错误分支。规则轨迹为合成测试，不能作为研究结论。

## 06 · 2026-12-14 合成验证
Linux、Python 3.12、SQLite、系统 Chromium，复用已有虚拟环境与 node_modules。未调用外部模型。初始 main 8c54c27，本地开发库 db current 为 0002，未在原库做迁移。仓库未发现 AGENTS.md、PROJECT_MASTER.md。

|实际命令（项目根目录）|结果|
|---|---|
|(cd backend && ../.venv/bin/python -m pytest -q --tb=short)|基线 75 passed。首次集成 84 passed。最终全量 88 passed，101.68 秒，不含运行中另新增的升级测试|
|(cd backend && ../.venv/bin/python -m pytest tests/test_research.py -q -x --tb=short)|13 passed，合成测试，含分配、延迟、退出、审核漂移、权限、审计、故障注入、501 行分页。后续缺席处理与跨接口限制在最终全量中验证|
|(cd backend && ../.venv/bin/python -m pytest tests/test_upgrade06.py -q --tb=short)|另跑 1 passed。向 0005 写合成账号、告知、事件，升级后逐行比较上述三表与 policy，外键检查无异常，无自动项目|
|DATABASE_URL=sqlite:////tmp/phase06new.sqlite bash scripts/api.sh db upgrade|隔离库先升级至 0005，新增迁移后升级至 0006|
|同库 bash scripts/api.sh db migrate -m research --rev-id 0006，随后 upgrade、db check|生成增量迁移，check 无新差异。不要在已有迁移的交付版本重新生成|
|npm --prefix frontend run typecheck 和 npm --prefix frontend run build|基线和最终均通过，最终构建 25.23 秒|
|CHROMIUM_PATH=/usr/bin/chromium bash scripts/browser-test.sh|基线 12 passed，最终 13 passed。桌面 1440、平板 768、手机 390 路由回归。新流程使用 1280 研究端与 390 学生端，合成建项、同意、固定干预、核查和下载，后端运行日志未见 500|
|CHROMIUM_PATH=/usr/bin/chromium bash scripts/browser-test.sh research.spec.ts|定位修正后 1 passed。浏览器脚本使用临时库、随机口令和合成数据。非交互 getpass 和颜色环境提示不影响结果|
|git diff --check|通过|

初始 Flask manage 端点重名，改为 manage_study。故障注入路径误指蓝图，改为模块引用。Vue 标签未闭合及重复 run 包装导致类型报错，已修复。首次浏览器集成 12 通过 1 失败，课程选择器精确文本超时，调整定位并保留切课前阶段配置，单项及全量重跑通过。未实测 Windows、物理手机、真实随访、正式研究数据、PostgreSQL、多机并发、外部模型、生产部署与全面安全审计。未覆盖每一种质量异常及所有错误页面。
